"""Server-only scoped Apprentice curriculum adapter. Source requests are GET-only.

All network requests use the configured origin. Opaque pagination values cannot
redirect credentials. An incomplete snapshot is never returned as authoritative.
"""

from __future__ import annotations

import json
import os
import re
import secrets
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Literal
from urllib.parse import urlsplit

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

MAX_RESPONSE_BYTES = 2 * 1024 * 1024
MAX_PAGES = 20
MAX_MODULES = 10
MAX_CURSOR_LENGTH = 16000


class SourceError(Exception):
    def __init__(self, code: str, status: int | None = None):
        self.code = code
        self.status = status
        super().__init__(code)


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class CapabilityFlags(StrictModel):
    inventory: Literal[True]
    content: bool
    quizzes: bool
    media: bool
    legacy: Literal[False]
    writes: Literal[False]


class CapabilityContract(StrictModel):
    schema_version: Literal["1"]
    source_id: str
    native_engine: str | None = None
    contract: Literal["curriculum_inventory", "curriculum_content"]
    max_page_size: int = Field(ge=1, le=100)
    max_modules: int = Field(ge=1, le=10)
    module_count: int = Field(ge=1, le=10)
    snapshot_consistency: Literal["revision_bound_abort_on_change"]
    capabilities: CapabilityFlags


class ModulePayload(StrictModel):
    programme_id: str | None
    cohort_id: str | None
    group_id: str | None
    title: str
    start_date: str | None
    end_date: str | None
    schedule_mode: str | None
    week_count: int = Field(ge=0)
    component_count: int = Field(ge=0)
    component_types: list[str]


class InventoryItem(StrictModel):
    external_id: str = Field(min_length=1, max_length=128)
    entity_type: Literal["module"]
    op: Literal["upsert", "delete"]
    revision: str = Field(min_length=1, max_length=128)
    payload: ModulePayload | None = None

    @model_validator(mode="after")
    def valid_payload(self):
        if (self.op == "upsert") != (self.payload is not None):
            raise ValueError("payload does not match operation")
        return self


class Page(StrictModel):
    schema_version: Literal["1"]
    source_id: str
    source_as_of: str
    snapshot_id: str | None = None
    items: list[InventoryItem] = Field(max_length=100)
    complete: bool
    next_cursor: str | None = Field(default=None, max_length=MAX_CURSOR_LENGTH)
    changes_cursor: str | None = Field(default=None, max_length=MAX_CURSOR_LENGTH)

    @model_validator(mode="after")
    def consistent_cursors(self):
        if self.complete:
            if self.next_cursor is not None or not self.changes_cursor:
                raise ValueError("complete page must have a checkpoint only")
        elif not self.next_cursor or self.changes_cursor is not None:
            raise ValueError("partial page must have a continuation only")
        return self


@dataclass(frozen=True)
class SourceConfig:
    base_url: str
    source_id: str
    token: str = field(repr=False)
    enabled: bool = False
    expires_at: datetime | None = None

    @classmethod
    def from_env(cls):
        expires = os.getenv("LMS_SOURCE_TOKEN_EXPIRES_AT", "")
        try:
            expires_at = datetime.fromisoformat(expires) if expires else None
        except ValueError:
            raise SourceError("source_misconfigured") from None
        return cls(
            base_url=os.getenv("LMS_SOURCE_BASE_URL", ""),
            source_id=os.getenv("LMS_SOURCE_ID", ""),
            token=os.getenv("LMS_SOURCE_TOKEN", ""),
            enabled=os.getenv("LMS_SOURCE_ENABLED", "0") == "1",
            expires_at=expires_at,
        )

    def validate(self):
        if not self.enabled:
            raise SourceError("source_disabled")
        if self.expires_at is not None:
            if self.expires_at.tzinfo is None:
                raise SourceError("source_misconfigured")
            if datetime.now(UTC) >= self.expires_at:
                raise SourceError("source_credential_expired")
        try:
            parts = urlsplit(self.base_url)
            port = parts.port
        except ValueError:
            raise SourceError("source_misconfigured") from None
        if (
            parts.scheme != "https"
            or not parts.hostname
            or parts.username
            or parts.password
            or port not in (None, 443)
            or parts.query
            or parts.fragment
            or parts.path not in {"/login_api/content-export/v1/", "/login_api/content-export/v2/"}
            or not self.source_id
            or not re.fullmatch(r"[A-Za-z0-9_-]{32,512}", self.token)
        ):
            raise SourceError("source_misconfigured")


@dataclass
class RequestMetrics:
    requests: int = 0
    response_bytes: int = 0
    retries: int = 0


class ApprenticeSource:
    """One client per connection/worker; maximum one request per second."""

    operations = frozenset({"capabilities", "snapshot", "changes"})
    operation_pattern = r"modules/[A-Za-z0-9_.:-]{1,128}/(content|media)"
    max_response_bytes = MAX_RESPONSE_BYTES

    def __init__(
        self,
        config: SourceConfig,
        *,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
        timeout: float = 20,
        max_attempts: int = 3,
    ):
        config.validate()
        self.config = config
        self.metrics = RequestMetrics()
        self._max_attempts = max(1, min(3, max_attempts))
        self._sleep, self._clock = sleep, clock
        self._last_request: float | None = None
        self._client = httpx.Client(
            transport=transport,
            timeout=httpx.Timeout(timeout, connect=min(5, timeout)),
            follow_redirects=False,
            trust_env=False,
        )

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self._client.close()

    def _get(self, operation: str, params: dict | None = None) -> dict:
        if operation not in self.operations and not re.fullmatch(self.operation_pattern, operation):
            raise SourceError("unsupported_operation")
        for attempt in range(self._max_attempts):
            if self._last_request is not None:
                self._sleep(max(0.0, 1.0 - (self._clock() - self._last_request)))
            self._last_request = self._clock()
            self.metrics.requests += 1
            status = None
            retry_after = None
            try:
                with self._client.stream(
                    "GET",
                    self.config.base_url + operation,
                    params=params,
                    headers={"Authorization": "Bearer " + self.config.token, "Accept": "application/json"},
                ) as response:
                    status = response.status_code
                    retry_after = response.headers.get("Retry-After")
                    if status == 200:
                        if response.headers.get("content-type", "").split(";", 1)[0] != "application/json":
                            raise SourceError("invalid_content_type")
                        body = bytearray()
                        for chunk in response.iter_bytes():
                            self.metrics.response_bytes += len(chunk)
                            if len(body) + len(chunk) > self.max_response_bytes:
                                raise SourceError("response_too_large")
                            body.extend(chunk)
                        try:
                            payload = json.loads(body)
                        except (ValueError, UnicodeError):
                            raise SourceError("invalid_json") from None
                        if not isinstance(payload, dict):
                            raise SourceError("invalid_contract")
                        return payload
            except httpx.TransportError:
                status = None
            finally:
                # Leave a full interval after completion, accounting for server
                # queue/transport latency before its rate bucket starts.
                self._last_request = self._clock()
            if status not in (None, 429, 500, 502, 503, 504):
                raise SourceError(
                    {
                        401: "source_unauthorised",
                        403: "source_forbidden",
                        409: "snapshot_changed",
                        410: "cursor_expired",
                    }.get(status, "source_http_error"),
                    status,
                )
            if attempt == self._max_attempts - 1:
                raise SourceError("source_unavailable", status)
            # Honour a numeric Retry-After up to the budget. A longer pause is
            # handed to the worker scheduler instead of retrying too early.
            delay = 2**attempt + secrets.randbelow(251) / 1000
            if retry_after:
                try:
                    required = float(retry_after)
                except ValueError:
                    raise SourceError("source_retry_later", status) from None
                if not 0 <= required <= 30:
                    raise SourceError("source_retry_later", status)
                delay = max(delay, required)
            self.metrics.retries += 1
            self._sleep(delay)
        raise SourceError("source_unavailable")

    def capabilities(self) -> dict:
        try:
            payload = CapabilityContract.model_validate(self._get("capabilities"))
        except ValidationError:
            raise SourceError("unsupported_contract") from None
        if payload.source_id != self.config.source_id:
            raise SourceError("unsupported_contract")
        return payload.model_dump()

    def _page(self, operation, params) -> Page:
        try:
            page = Page.model_validate(self._get(operation, params))
        except ValidationError:
            raise SourceError("invalid_contract") from None
        if page.source_id != self.config.source_id:
            raise SourceError("wrong_source")
        return page

    def snapshot(self, *, page_size=100) -> tuple[list[InventoryItem], str]:
        if isinstance(page_size, bool) or not isinstance(page_size, int) or not 1 <= page_size <= 100:
            raise SourceError("invalid_page_size")
        items, seen_ids, seen_cursors = [], set(), set()
        cursor = None
        identity = None
        as_of = None
        for _ in range(MAX_PAGES):
            params = {"page_size": page_size}
            if cursor:
                params["cursor"] = cursor
            page = self._page("snapshot", params)
            if not page.snapshot_id:
                raise SourceError("invalid_snapshot")
            if identity is None:
                identity, as_of = page.snapshot_id, page.source_as_of
            if identity != page.snapshot_id or as_of != page.source_as_of:
                raise SourceError("snapshot_changed")
            for item in page.items:
                if item.external_id in seen_ids or (items and item.external_id <= items[-1].external_id):
                    raise SourceError("invalid_item_order")
                seen_ids.add(item.external_id)
                items.append(item)
                if len(items) > MAX_MODULES:
                    raise SourceError("module_budget_exceeded")
            if page.complete:
                return items, page.changes_cursor
            cursor = page.next_cursor
            if not page.items or cursor in seen_cursors:
                raise SourceError("pagination_loop")
            seen_cursors.add(cursor)
        raise SourceError("page_budget_exceeded")

    def changes(self, cursor: str) -> Page:
        if not cursor or len(cursor) > MAX_CURSOR_LENGTH:
            raise SourceError("invalid_cursor")
        page = self._page("changes", {"cursor": cursor})
        if not page.complete or len({x.external_id for x in page.items}) != len(page.items):
            raise SourceError("invalid_changes")
        return page

    def content(self, module_id: str) -> dict:
        if not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", module_id):
            raise SourceError("invalid_module_id")
        bundle = {k: [] for k in ("weeks", "components", "quizzes", "sessions", "occurrences")}
        names = {
            "module": "module",
            "week": "weeks",
            "component": "components",
            "quiz": "quizzes",
            "session": "sessions",
            "occurrence": "occurrences",
        }
        identity = as_of = expected_count = None
        cursor = None
        seen, cursors = set(), set()
        initial_bytes = self.metrics.response_bytes
        for _ in range(300):
            params = {"page_size": 100}
            if cursor:
                params["cursor"] = cursor
            page = self._get(f"modules/{module_id}/content", params)
            if self.metrics.response_bytes - initial_bytes > 32 * 1024 * 1024:
                raise SourceError("content_budget_exceeded")
            if (
                page.get("schema_version") != "1"
                or page.get("source_id") != self.config.source_id
                or page.get("module_id") != module_id
                or not isinstance(page.get("items"), list)
                or not isinstance(page.get("complete"), bool)
            ):
                raise SourceError("invalid_content_contract")
            if identity is None:
                identity, as_of, expected_count = (
                    page.get("snapshot_id"),
                    page.get("source_as_of"),
                    page.get("record_count"),
                )
            if not identity or (identity, as_of, expected_count) != (
                page.get("snapshot_id"),
                page.get("source_as_of"),
                page.get("record_count"),
            ):
                raise SourceError("snapshot_changed")
            for row in page["items"]:
                if not isinstance(row, dict) or set(row) != {"entity_type", "external_id", "payload"}:
                    raise SourceError("invalid_content_contract")
                kind, key = row["entity_type"], row["external_id"]
                if (
                    kind not in names
                    or not isinstance(key, str)
                    or (kind, key) in seen
                    or not isinstance(row["payload"], dict)
                ):
                    raise SourceError("invalid_content_contract")
                seen.add((kind, key))
                if kind == "module":
                    if key != module_id:
                        raise SourceError("wrong_module")
                    bundle["module"] = row["payload"]
                else:
                    bundle[names[kind]].append(row["payload"])
            if page["complete"]:
                if (
                    page.get("next_cursor") is not None
                    or len(seen) != expected_count
                    or "module" not in bundle
                ):
                    raise SourceError("incomplete_content")
                canonical = json.dumps(bundle, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
                import hashlib

                if hashlib.sha256(canonical.encode()).hexdigest() != identity:
                    raise SourceError("content_hash_mismatch")
                return {"fingerprint": identity, "source_as_of": as_of, "payload": bundle}
            cursor = page.get("next_cursor")
            if (
                not isinstance(cursor, str)
                or not cursor
                or len(cursor) > MAX_CURSOR_LENGTH
                or cursor in cursors
                or not page["items"]
            ):
                raise SourceError("pagination_loop")
            cursors.add(cursor)
        raise SourceError("page_budget_exceeded")

    def media(self, module_id: str, component_id: str, asset_id: str) -> dict:
        if not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", module_id):
            raise SourceError("invalid_module_id")
        data = self._get(f"modules/{module_id}/media", {"component_id": component_id, "asset_id": asset_id})
        if data.get("schema_version") != "1" or data.get("source_id") != self.config.source_id:
            raise SourceError("invalid_media_contract")
        url = data.get("url")
        try:
            parsed = urlsplit(url)
        except (TypeError, ValueError):
            raise SourceError("invalid_media_contract") from None
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
            raise SourceError("invalid_media_contract")
        return data

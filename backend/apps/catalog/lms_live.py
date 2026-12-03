"""Read curriculum on demand from the LMS's authoritative database.

Only catalogue metadata belongs in Evidrise's catalogue. Full lesson definitions
are cached briefly in Redis, never copied into a second curriculum database.
"""

import hashlib
import os
import time
from copy import deepcopy
from dataclasses import replace
from datetime import UTC, datetime
from urllib.parse import urlsplit
from uuid import uuid4

from django.core.cache import cache
from redis.exceptions import RedisError

from .lms_source import ApprenticeSource, SourceConfig, SourceError

LIVE_MARKER = "lms-authoritative-content-v2"


def live_enabled():
    return os.getenv("LMS_SOURCE_LIVE", "0") == "1"


def is_live(revision):
    return getattr(revision, "fingerprint", None) == LIVE_MARKER


def inspect_outline(
    payload, *, sessions_supported=False, assignments_supported=False, reflections_supported=False
):
    """Readiness uses source references; it never saves lesson/quiz definitions."""
    from core.lms_content import incomplete_media_reference, media_supported, playback_policy

    from .lms_sync import KNOWN_TYPES

    errors = []
    components = payload["components"]
    if not components:
        errors.append("empty_curriculum")
    for row in components:
        key, kind, values = row["id"], row["type"], row.get("settings", {})
        if kind not in KNOWN_TYPES:
            errors.append("unsupported_type:" + key)
        if kind in {"video", "podcast", "powerpoint"} and not row.get("assets"):
            errors.append("missing_media:" + key)
        if any(incomplete_media_reference(a.get("uri")) for a in row.get("assets", [])):
            errors.append("source_reference_incomplete:" + key)
        elif any(not media_supported(a.get("uri"), a.get("kind")) for a in row.get("assets", [])):
            errors.append("unsupported_media:" + key)
        if kind in {"video", "podcast"} and playback_policy(values) is None:
            errors.append("playback_policy_review:" + key)
        if kind == "reading" and not (row.get("has_body") or row.get("assets")):
            errors.append("empty_reading:" + key)
        if kind == "quiz":
            quiz = row.get("quiz_summary") or {}
            if not quiz.get("question_count"):
                errors.append("missing_quiz:" + key)
            elif quiz.get("limit_attempts") and not (
                isinstance(values.get("attemptsAllowed"), int) and values["attemptsAllowed"] > 0
            ):
                errors.append("attempt_policy_review:" + key)
        if kind in {"live_session", "recording_placeholder"} and not sessions_supported:
            errors.append("recording_or_schedule_review:" + key)
        if (
            not (kind == "assignment" and assignments_supported)
            and not reflections_supported
            and (
                kind == "assignment"
                or row.get("workplace_evidence_required")
                or row.get("tutor_validation_required")
                or row.get("coach_validation_required")
            )
        ):
            errors.append("evidence_workflow_required:" + key)
    return errors


class LiveSource(ApprenticeSource):
    operations = frozenset({"capabilities", "catalogue"})
    operation_pattern = r"modules/[A-Za-z0-9_.:-]{1,128}/(outline|media|delivery|recording|cover|components/[A-Za-z0-9_.:-]{1,128})"
    max_response_bytes = 8 * 1024 * 1024

    def __init__(self, config=None, **kwargs):
        config = config or SourceConfig.from_env()
        super().__init__(replace(config, base_url=config.base_url.replace("/v1/", "/v2/")), **kwargs)
        self._conditional_catalogue = False

    def _envelope(self, data, module_id=None):
        if (
            data.get("schema_version") != "2"
            or data.get("source_id") != self.config.source_id
            or (module_id is not None and data.get("module_id") != module_id)
        ):
            raise SourceError("invalid_live_contract")
        return data

    def capabilities(self):
        result = self._envelope(self._get("capabilities"))
        if result.get("storage") != "source" or result.get("writes") is not False:
            raise SourceError("invalid_live_contract")
        if result.get("scope") != "all":
            raise SourceError("all_catalogue_not_enabled")
        self._conditional_catalogue = result.get("conditional_catalogue") is True
        return result

    def catalogue(self, known_revision=None):
        if not self._conditional_catalogue:
            known_revision = None
        rows = []
        cursors = set()
        cursor = None
        revision = None
        expected = None
        for _ in range(101):
            page = self._envelope(
                self._get(
                    "catalogue",
                    {
                        "limit": 100,
                        **({"cursor": cursor} if cursor else {}),
                        **({"revision": known_revision} if known_revision else {}),
                    },
                )
            )
            if page.get("storage") != "source" or not isinstance(page.get("items"), list):
                raise SourceError("invalid_live_contract")
            if revision is None:
                revision, expected = page.get("revision"), page.get("count")
            if page.get("revision") != revision or page.get("count") != expected:
                raise SourceError("snapshot_changed")
            if not isinstance(expected, int) or not 0 <= expected <= 10000:
                raise SourceError("catalogue_budget_exceeded")
            if page.get("unchanged") is True:
                if cursor or page["items"] or revision != known_revision or page.get("complete") is not True:
                    raise SourceError("invalid_live_contract")
                return None, revision
            rows.extend(page["items"])
            if page.get("complete") is True:
                identities = [row.get("id") for row in rows if isinstance(row, dict)]
                if len(rows) != expected or len(identities) != len(rows) or len(set(identities)) != len(rows):
                    raise SourceError("invalid_entity_identity")
                return rows, revision
            cursor = page.get("next_cursor")
            if not isinstance(cursor, str) or not cursor or cursor in cursors or len(cursor) > 16000:
                raise SourceError("pagination_loop")
            cursors.add(cursor)
        raise SourceError("page_budget_exceeded")

    def outline(self, module_id):
        result = self._envelope(self._get(f"modules/{module_id}/outline"), module_id)
        payload = result.get("payload")
        if not isinstance(payload, dict) or payload.get("module", {}).get("id") != module_id:
            raise SourceError("invalid_live_contract")
        if not all(
            isinstance(payload.get(key), list)
            for key in ("weeks", "components", "quizzes", "sessions", "occurrences")
        ):
            raise SourceError("invalid_live_contract")
        return result

    def activity(self, module_id, component_id):
        result = self._envelope(self._get(f"modules/{module_id}/components/{component_id}"), module_id)
        row = result.get("payload")
        if (
            not isinstance(row, dict)
            or row.get("id") != component_id
            or row.get("module_catalogue_id") != module_id
        ):
            raise SourceError("invalid_live_contract")
        return result

    def media(self, module_id, component_id, asset_id):
        result = self._envelope(
            self._get(f"modules/{module_id}/media", {"component_id": component_id, "asset_id": asset_id})
        )
        try:
            url = urlsplit(result["url"])
            expiry = datetime.fromisoformat(result["expires_at"].replace("Z", "+00:00"))
            if (
                url.scheme != "https"
                or url.username
                or url.password
                or not url.hostname
                or expiry.tzinfo is None
                or not 0 < (expiry - datetime.now(UTC)).total_seconds() <= 600
            ):
                raise ValueError()
        except (ValueError, KeyError, TypeError, AttributeError):
            raise SourceError("invalid_media_contract") from None
        return result

    def delivery(self, module_id):
        result = self._envelope(self._get(f"modules/{module_id}/delivery"), module_id)
        payload = result.get("payload")
        if (
            not isinstance(payload, dict)
            or payload.get("module", {}).get("id") != module_id
            or not isinstance(payload.get("occurrences"), list)
            or len(payload["occurrences"]) > 10000
        ):
            raise SourceError("invalid_live_contract")
        return result

    def cover(self, module_id):
        result = self._envelope(self._get(f"modules/{module_id}/cover"), module_id)
        try:
            parsed = urlsplit(result["url"])
            expiry = datetime.fromisoformat(result["expires_at"].replace("Z", "+00:00"))
            if (
                result.get("kind") != "image"
                or parsed.scheme != "https"
                or not parsed.hostname
                or parsed.username
                or parsed.password
                or expiry.tzinfo is None
                or not 0 < (expiry - datetime.now(UTC)).total_seconds() <= 600
            ):
                raise ValueError()
        except (ValueError, KeyError, TypeError, AttributeError):
            raise SourceError("invalid_media_contract") from None
        return result

    def recording(self, module_id, occurrence_id, artifact_id):
        result = self._envelope(
            self._get(
                f"modules/{module_id}/recording",
                {
                    "occurrence_id": occurrence_id,
                    "artifact_id": artifact_id,
                },
            ),
            module_id,
        )
        value = result.get("payload") or {}
        try:
            url = urlsplit(value["url"])
            expiry = datetime.fromisoformat(value["expires_at"].replace("Z", "+00:00"))
            valid = (
                value["occurrence_id"] == occurrence_id
                and value["artifact_id"] == artifact_id
                and value["kind"] in {"video", "bunny_embed"}
                and url.scheme == "https"
                and not url.username
                and not url.password
                and bool(url.hostname)
                and expiry.tzinfo is not None
                and 0 < (expiry - datetime.now(UTC)).total_seconds() <= 600
            )
            if not valid:
                raise ValueError()
        except (KeyError, ValueError, TypeError, AttributeError):
            raise SourceError("invalid_media_contract") from None
        return value


def cache_call(operation, *args, **kwargs):
    try:
        return getattr(cache, operation)(*args, **kwargs)
    except (RedisError, OSError):
        raise SourceError("content_cache_unavailable") from None


def read_live(source_course, component_id=None, *, refresh=False, _delivery=False):
    config = SourceConfig.from_env()
    if config.source_id != source_course.connection.source_id:
        raise SourceError("wrong_source")
    operation = "delivery" if _delivery else "component:" + component_id if component_id else "outline"
    key = (
        "lms-live:"
        + hashlib.sha256(f"{config.source_id}:{source_course.external_id}:{operation}".encode()).hexdigest()
    )
    result = None if refresh else cache_call("get", key)
    if result is not None:
        return deepcopy(result)
    lock = key + ":lock"
    lease = uuid4().hex
    if not cache_call("add", lock, lease, timeout=45):
        for _ in range(50):
            time.sleep(0.1)
            result = cache_call("get", key)
            if result is not None:
                return deepcopy(result)
        raise SourceError("source_read_in_progress")
    try:
        with LiveSource(config) as source:
            result = (
                source.delivery(source_course.external_id)
                if _delivery
                else source.activity(source_course.external_id, component_id)
                if component_id
                else source.outline(source_course.external_id)
            )
        # This is a bounded request cache, not a persisted content mirror.
        cache_call("set", key, result, timeout=30)
        return deepcopy(result)
    finally:
        try:
            if cache_call("get", lock) == lease:
                cache_call("delete", lock)
        except SourceError:
            pass  # The bounded lock expires; this must not mask the source result.


def read_delivery(source_course, *, refresh=False):
    return read_live(source_course, refresh=refresh, _delivery=True)

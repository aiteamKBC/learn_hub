"""Hermetic transport and atomic snapshot tests; no Django or database setup."""

import unittest
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import httpx

from apps.catalog.lms_source import ApprenticeSource, SourceConfig, SourceError

CONFIG = SourceConfig(
    "https://source.test/login_api/content-export/v1/",
    "source-test",
    "synthetic-token-for-unit-testing-only",
    True,
)


def item(key="m1", **changes):
    return {
        "external_id": key,
        "entity_type": "module",
        "op": "upsert",
        "revision": "r1",
        "payload": {
            "programme_id": "p1",
            "cohort_id": "c1",
            "group_id": "g1",
            "title": key,
            "start_date": None,
            "end_date": None,
            "schedule_mode": "weekly",
            "week_count": 1,
            "component_count": 2,
            "component_types": ["video", "quiz"],
        },
        **changes,
    }


def page(items=None, **changes):
    return {
        "schema_version": "1",
        "source_id": "source-test",
        "source_as_of": "2026-12-01T12:00:00Z",
        "snapshot_id": "s1",
        "items": [item()] if items is None else items,
        "complete": True,
        "next_cursor": None,
        "changes_cursor": "checkpoint",
        **changes,
    }


class SourceTransportTests(unittest.TestCase):
    def test_standalone_modules_can_omit_programme_cohort_and_group(self):
        row = item()
        row["payload"].update(programme_id=None, cohort_id=None, group_id=None)
        client = self.client(lambda request: httpx.Response(200, json=page([row])))
        items, _ = client.snapshot()
        self.assertIsNone(items[0].payload.group_id)

    def client(self, handler, **kwargs):
        client = ApprenticeSource(
            CONFIG, transport=httpx.MockTransport(handler), sleep=lambda _: None, **kwargs
        )
        self.addCleanup(client._client.close)
        return client

    def assert_error(self, code, action):
        with self.assertRaises(SourceError) as error:
            action()
        self.assertEqual(error.exception.code, code)

    def test_configuration_is_disabled_by_default_and_requires_https(self):
        for config in (
            replace(CONFIG, enabled=False),
            replace(CONFIG, base_url="http://source.test/login_api/content-export/v1/"),
            replace(CONFIG, base_url="https://user:password@source.test/login_api/content-export/v1/"),
            replace(CONFIG, base_url=CONFIG.base_url + "?token=private"),
            replace(CONFIG, token="short"),
        ):
            with self.subTest(base_url=config.base_url), self.assertRaises(SourceError):
                ApprenticeSource(config)
        self.assertNotIn(CONFIG.token, repr(CONFIG))
        self.assert_error(
            "source_credential_expired",
            lambda: ApprenticeSource(replace(CONFIG, expires_at=datetime.now(UTC) - timedelta(seconds=1))),
        )

    def test_credentials_never_follow_redirects(self):
        requests = []

        def handler(request):
            requests.append(request)
            return httpx.Response(302, headers={"Location": "https://other.test/steal"})

        self.assert_error("source_http_error", lambda: self.client(handler).snapshot())
        self.assertEqual(len(requests), 1)
        self.assertEqual(requests[0].url.host, "source.test")

    def test_opaque_cursor_cannot_change_origin(self):
        requests = []

        def handler(request):
            requests.append(request)
            if len(requests) == 1:
                return httpx.Response(
                    200,
                    json=page(complete=False, next_cursor="https://other.test/token", changes_cursor=None),
                )
            self.assertEqual(request.url.params["cursor"], "https://other.test/token")
            return httpx.Response(200, json=page([item("m2")]))

        received, checkpoint = self.client(handler).snapshot(page_size=1)
        self.assertEqual([x.external_id for x in received], ["m1", "m2"])
        self.assertEqual(checkpoint, "checkpoint")
        self.assertTrue(all(request.url.host == "source.test" for request in requests))

    def test_non_retryable_denials_and_cursor_errors_are_not_retried(self):
        for status, code in (
            (401, "source_unauthorised"),
            (403, "source_forbidden"),
            (409, "snapshot_changed"),
            (410, "cursor_expired"),
        ):
            client = self.client(lambda _, status=status: httpx.Response(status))
            self.assert_error(code, client.snapshot)
            self.assertEqual(client.metrics.requests, 1)

    def test_retry_budget_and_retry_after_are_bounded(self):
        client = self.client(lambda _: httpx.Response(503, headers={"Retry-After": "2"}))
        self.assert_error("source_unavailable", client.snapshot)
        self.assertEqual((client.metrics.requests, client.metrics.retries), (3, 2))
        client = self.client(lambda _: httpx.Response(429, headers={"Retry-After": "60"}))
        self.assert_error("source_retry_later", client.snapshot)
        self.assertEqual(client.metrics.requests, 1)

    def test_network_failure_has_safe_error_without_transport_details(self):
        def handler(request):
            raise httpx.ConnectError("private token " + CONFIG.token, request=request)

        client = self.client(handler)
        with self.assertRaises(SourceError) as error:
            client.snapshot()
        self.assertNotIn(CONFIG.token, str(error.exception))
        self.assertEqual(client.metrics.requests, 3)

    def test_response_size_content_type_json_and_schema_are_checked(self):
        responses = [
            (httpx.Response(200, text="<html>login</html>"), "invalid_content_type"),
            (httpx.Response(200, content=b"{", headers={"Content-Type": "application/json"}), "invalid_json"),
            (httpx.Response(200, json=page(schema_version="2")), "invalid_contract"),
            (
                httpx.Response(
                    200, json=page(items=[item(payload={**item()["payload"], "answer_key": "private"})])
                ),
                "invalid_contract",
            ),
            (
                httpx.Response(
                    200, content=b"x" * (2 * 1024 * 1024 + 1), headers={"Content-Type": "application/json"}
                ),
                "response_too_large",
            ),
        ]
        for response, code in responses:
            with self.subTest(code=code):
                self.assert_error(code, self.client(lambda _, response=response: response).snapshot)

    def test_partial_snapshot_is_never_returned_after_failure(self):
        counter = 0

        def handler(request):
            nonlocal counter
            counter += 1
            if counter == 1:
                return httpx.Response(200, json=page(complete=False, next_cursor="next", changes_cursor=None))
            return httpx.Response(409)

        self.assert_error("snapshot_changed", self.client(handler).snapshot)

    def test_duplicate_reordered_empty_and_looping_pages_are_rejected(self):
        for second, code in (
            (page([item("m1")]), "invalid_item_order"),
            (page([item("a1")]), "invalid_item_order"),
            (page([], complete=False, next_cursor="next", changes_cursor=None), "pagination_loop"),
            (page([item("m2")], complete=False, next_cursor="next", changes_cursor=None), "pagination_loop"),
            (page([item("m2")], snapshot_id="other"), "snapshot_changed"),
            (page([item("m2")], source_id="other"), "wrong_source"),
        ):
            responses = iter([page(complete=False, next_cursor="next", changes_cursor=None), second])
            with self.subTest(code=code):
                self.assert_error(
                    code,
                    self.client(
                        lambda _, responses=responses: httpx.Response(200, json=next(responses))
                    ).snapshot,
                )

    def test_inconsistent_completion_and_tombstone_payload_are_rejected(self):
        for value in (
            page(changes_cursor=None),
            page(next_cursor="unexpected"),
            page([item(op="delete")]),
            page([item(payload=None)]),
        ):
            self.assert_error(
                "invalid_contract",
                self.client(lambda _, value=value: httpx.Response(200, json=value)).snapshot,
            )

    def test_no_change_and_explicit_delete_delta(self):
        body = page([item(op="delete", payload=None)], snapshot_id=None)
        client = self.client(lambda request: httpx.Response(200, json=body))
        result = client.changes("checkpoint")
        self.assertEqual(result.items[0].op, "delete")
        self.assertIsNone(result.items[0].payload)

    def test_unknown_capabilities_prevent_use(self):
        client = self.client(
            lambda _: httpx.Response(200, json={"schema_version": "2", "source_id": "source-test"})
        )
        self.assert_error("unsupported_contract", client.capabilities)


if __name__ == "__main__":
    unittest.main()

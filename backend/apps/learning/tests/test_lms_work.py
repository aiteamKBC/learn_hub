"""Local monthly submission, file/booking ownership, history and staff review."""

import base64
import io
import json
from copy import deepcopy
from datetime import UTC, datetime
from unittest.mock import patch
from zipfile import ZipFile

import httpx
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.catalog.lms_live import LIVE_MARKER
from apps.catalog.lms_models import LmsConnection, LmsContentRevision, LmsCourse
from apps.identity.models import User
from apps.learning import lms_coaching, lms_services, lms_work_files
from apps.learning.lms_models import LmsProgress
from apps.learning.lms_work_models import LmsSubmission, LmsWorkFile, LmsWorkRevision
from apps.learning.lms_work_rules import engine
from apps.learning.lms_work_schemas import LmsWorkAnswers
from core.errors import ServiceError
from core.tenancy import tenant_context
from core.tests.base import SchemaTransactionTestCase

from .test_lms_work_rules import payload


class LocalLmsWorkTests(SchemaTransactionTestCase):
    def setUp(self):
        self.staff = User.objects.create_user(
            "work-staff@example.test", "x", is_staff=True, full_name="Local reviewer"
        )
        self.user = User.objects.create_user("work-learner@example.test", "x", full_name="Local learner")
        self.other = User.objects.create_user("work-other@example.test", "x")
        connection = LmsConnection.objects.create(source_id="work-tests")
        self.course = LmsCourse.objects.create(
            connection=connection,
            external_id="m1",
            source_title="Authored course",
            source_present=True,
            delivery_kind="recorded",
        )
        revision = LmsContentRevision.objects.create(
            source_course=self.course,
            fingerprint=LIVE_MARKER,
            payload={"storage": LIVE_MARKER, "module_id": "m1"},
            supported=True,
            component_count=1,
            week_count=1,
            source_as_of=datetime.now(UTC),
        )
        self.course.latest_revision = self.course.published_revision = revision
        self.course.save()
        with tenant_context(staff=True):
            self.access = lms_services.grant(
                user=self.user, source_course=self.course, grant_key="local-work-1"
            )
            self.other_access = lms_services.grant(
                user=self.other, source_course=self.course, grant_key="local-work-2"
            )
        self.component = {
            "id": "c1",
            "type": "assignment",
            "title": "Source assignment",
            "source_revision": "source-v1",
            "assets": [],
            "settings": {},
            "work_requirements": {
                "engine": engine(),
                "topics": [
                    {
                        "id": "1",
                        "name": "Topic one",
                        "question": "Explain the improvement",
                        "instructions": "Use the source brief",
                        "resources": [],
                    },
                    {
                        "id": "3",
                        "name": "Topic three",
                        "question": "Compare the results",
                        "instructions": "",
                        "resources": [],
                    },
                ],
                "ksbs": [{"code": "K1", "title": "Knowledge", "description": "Authored standard"}],
                "calendar": {"today": "2026-12-02", "coveredYears": [2026, 2027, 2028], "bankHolidays": []},
                "expected_otjh": 3,
            },
        }
        self.read = patch(
            "apps.learning.lms_work.component_for", side_effect=lambda *a, **k: deepcopy(self.component)
        )
        self.source = self.read.start()
        self.addCleanup(self.read.stop)
        self.url = f"/api/v1/learning/lms/{self.access.pk}/components/c1/work"
        self.client.force_login(self.user)
        cache.clear()

    def answers(self):
        original = payload()
        return {key: original[key] for key in LmsWorkAnswers.model_fields if key in original}

    def save(self, answers=None, version=0, topic="1", source="source-v1"):
        return self.client.patch(
            self.url + "/" + topic,
            json.dumps(
                {"expected_version": version, "source_revision": source, "answers": answers or self.answers()}
            ),
            content_type="application/json",
        )

    def slot(self):
        with tenant_context(staff=True):
            return lms_coaching.create_slot(
                by=self.staff,
                source_course=self.course,
                coach_id=self.staff.pk,
                starts_at=datetime(2026, 12, 21, 11, tzinfo=UTC),
                ends_at=datetime(2026, 12, 21, 12, tzinfo=UTC),
                join_url="https://teams.microsoft.com/local-coaching",
            )

    def submitted(self):
        slot = self.slot()
        booking = self.client.post(
            f"/api/v1/learning/lms/{self.access.pk}/coaching/bookings",
            json.dumps({"slot_id": str(slot.pk), "month": "2026-12"}),
            content_type="application/json",
        )
        self.assertEqual(booking.status_code, 200, booking.content)
        answers = self.answers()
        answers["monthlyAssignment"]["meetingKey"] = booking.json()["id"]
        first = self.save(answers)
        self.assertEqual(first.status_code, 200, first.content)
        export = self.client.post(
            self.url + "/1/presentation",
            json.dumps({"expected_version": first.json()["version"]}),
            content_type="application/json",
        )
        self.assertEqual(export.status_code, 200, export.content)
        with ZipFile(io.BytesIO(base64.b64decode(export.json()["content_base64"]))) as deck:
            self.assertIn("ppt/presentation.xml", deck.namelist())
        answers["monthlyAssignment"]["presentationToken"] = export.json()["presentation_token"]
        saved = self.save(answers, version=first.json()["version"])
        self.assertEqual(saved.status_code, 200, saved.content)
        self.assertTrue(all(check["passed"] for check in saved.json()["checks"]), saved.json()["checks"])
        response = self.client.post(
            self.url + "/1/submit",
            json.dumps({"expected_version": saved.json()["version"]}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        return response.json(), answers

    def test_end_to_end_save_export_submit_staff_review_preserves_versions_and_completes_locally(self):
        page = self.client.get(self.url)
        self.assertEqual(page.status_code, 200, page.content)
        self.assertEqual([t["id"] for t in page.json()["topics"]], ["1", "3"])
        submitted, answers = self.submitted()
        self.assertEqual(submitted["status"], "submitted")
        with tenant_context(user_id=self.user.pk):
            self.assertFalse(LmsProgress.objects.exists())
            self.assertEqual(LmsWorkRevision.objects.count(), 3)
        late = self.save(answers, version=2)
        self.assertEqual(late.status_code, 409)
        self.client.force_login(self.staff)
        queue = self.client.get("/api/v1/console/lms-work")
        self.assertEqual(queue.status_code, 200, queue.content)
        self.assertEqual(len(queue.json()["items"]), 1)
        reviewed = self.client.post(
            f"/api/v1/console/lms-work/{submitted['id']}/review",
            json.dumps(
                {
                    "expected_version": submitted["version"],
                    "decision": "accepted",
                    "feedback": "Accepted after reviewing the actual submitted work.",
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(reviewed.status_code, 200, reviewed.content)
        with tenant_context(staff=True):
            self.assertEqual(LmsWorkRevision.objects.count(), 4)
            self.assertIsNotNone(LmsProgress.objects.get().completed_at)
        self.assertIn("no-store", reviewed["Cache-Control"])

    def test_stale_autosaves_source_edits_and_unfinished_topics_do_not_overwrite_work(self):
        saved = self.save()
        self.assertEqual(saved.status_code, 200, saved.content)
        self.assertEqual(self.save(version=0).status_code, 409)
        self.assertEqual(self.save(topic="3").status_code, 409)
        self.component["source_revision"] = "source-v2"
        self.assertEqual(self.save(version=1).status_code, 409)
        self.assertTrue(self.client.get(self.url).json()["documents"][0]["source_changed"])
        with tenant_context(user_id=self.user.pk):
            self.assertEqual(LmsSubmission.objects.get().source_context["source_revision"], "source-v1")
            self.assertEqual(LmsWorkRevision.objects.count(), 1)

    def test_publication_checks_current_policy_ksbs_and_real_coaching_availability(self):
        from apps.catalog.lms_readiness import review

        outline = {"components": [{"id": "c1", "type": "assignment"}]}
        with (
            tenant_context(staff=True),
            patch("apps.learning.lms_services.content_outline", return_value=outline),
            patch("apps.catalog.lms_live.read_live", side_effect=lambda *a, **k: {"payload": self.component}),
        ):
            self.assertEqual(
                review(self.course, self.course.latest_revision)[0], ["coaching_availability_required"]
            )
            self.slot()
            self.assertEqual(review(self.course, self.course.latest_revision)[0], [])
            self.component["work_requirements"]["ksbs"] = []
            self.component["work_requirements"]["engine"] = "changed-source-policy"
            self.assertEqual(
                set(review(self.course, self.course.latest_revision)[0]),
                {"assignment_policy_review:c1", "assignment_ksbs_missing:c1"},
            )

    def test_returned_work_can_be_revised_but_stale_review_cannot_replace_the_decision(self):
        submitted, answers = self.submitted()
        review_url = f"/api/v1/console/lms-work/{submitted['id']}/review"
        self.client.force_login(self.staff)
        detail = self.client.get(f"/api/v1/console/lms-work/{submitted['id']}")
        self.assertEqual(detail.status_code, 200, detail.content)
        self.assertEqual(detail.json()["source_context"]["question"], "Explain the improvement")
        self.assertEqual(detail.json()["source_context"]["expected_hours"], 3)
        decision = {
            "expected_version": submitted["version"],
            "decision": "returned",
            "feedback": "Explain how the improvement was measured.",
        }
        response = self.client.post(review_url, json.dumps(decision), content_type="application/json")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(
            self.client.post(review_url, json.dumps(decision), content_type="application/json").status_code,
            409,
        )
        self.client.force_login(self.user)
        changed = self.save(answers, version=response.json()["version"])
        self.assertEqual(changed.status_code, 200, changed.content)
        self.assertEqual(changed.json()["status"], "draft")
        response = self.client.post(
            self.url + "/1/submit",
            json.dumps({"expected_version": changed.json()["version"]}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.client.force_login(self.staff)
        decision.update(
            expected_version=response.json()["version"],
            decision="partial",
            feedback="Reviewed and partially accepted with the recorded feedback.",
        )
        response = self.client.post(review_url, json.dumps(decision), content_type="application/json")
        self.assertEqual(response.status_code, 200, response.content)
        with tenant_context(staff=True):
            self.assertIsNotNone(LmsProgress.objects.get().completed_at)
            self.assertEqual(LmsWorkRevision.objects.count(), 7)
        self.client.force_login(self.user)
        self.assertEqual(self.save(answers, version=response.json()["version"]).status_code, 409)

    def test_incomplete_submission_does_not_erase_the_saved_draft(self):
        self.assertEqual(self.save().status_code, 200)
        response = self.client.post(
            self.url + "/1/submit", json.dumps({"expected_version": 1}), content_type="application/json"
        )
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["error"]["code"], "work_incomplete")
        with tenant_context(user_id=self.user.pk):
            row = LmsSubmission.objects.get()
            self.assertEqual(row.status, "draft")
            self.assertEqual(row.version, 1)
            self.assertEqual(row.payload["assignmentAnswer"], self.answers()["assignmentAnswer"])

    def test_other_learner_revocation_and_staff_routes_are_guarded_before_source_reads(self):
        self.assertEqual(self.save().status_code, 200)
        self.client.force_login(self.other)
        before = self.source.call_count
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.assertEqual(self.client.get("/api/v1/console/lms-work").status_code, 403)
        self.assertEqual(self.source.call_count, before)
        with tenant_context(user_id=self.other.pk):
            self.assertFalse(LmsSubmission.objects.exists())
        with tenant_context(staff=True):
            lms_services.revoke(self.access)
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertEqual(self.source.call_count, before)

    def test_other_drafts_daily_hours_and_client_identity_cannot_expand_the_claim(self):
        answers = self.answers()
        answers["monthlyAssignment"]["timeEntries"][0]["hours"] = 7.5
        answers["actualTimeHours"] = 7.5
        self.assertEqual(self.save(answers).status_code, 200)
        self.component["id"] = "c2"
        path = self.url.replace("/c1/", "/c2/") + "/1"
        response = self.client.patch(
            path,
            json.dumps({"expected_version": 0, "source_revision": "source-v1", "answers": self.answers()}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["error"]["code"], "daily_hours_limit")
        bad = self.answers()
        bad["learnerId"] = str(self.other.pk)
        self.assertEqual(self.save(bad, version=1).status_code, 422)

    def test_real_bookings_are_owned_idempotent_and_a_reserved_slot_cannot_be_taken(self):
        slot = self.slot()
        with tenant_context(user_id=self.user.pk):
            first = lms_coaching.book(
                user=self.user, access_id=self.access.pk, slot_id=slot.pk, month="2026-12"
            )
            self.assertEqual(
                lms_coaching.book(
                    user=self.user, access_id=self.access.pk, slot_id=slot.pk, month="2026-12"
                ).pk,
                first.pk,
            )
        with tenant_context(user_id=self.other.pk):
            self.assertEqual(
                lms_coaching.available(user=self.other, access_id=self.other_access.pk, month="2026-12")[
                    "items"
                ],
                [],
            )
            with self.assertRaises(ServiceError):
                lms_coaching.book(
                    user=self.other, access_id=self.other_access.pk, slot_id=slot.pk, month="2026-12"
                )
        with tenant_context(user_id=self.user.pk):
            lms_coaching.cancel(user=self.user, access_id=self.access.pk, booking_id=first.pk)
        with tenant_context(user_id=self.other.pk):
            self.assertTrue(
                lms_coaching.available(user=self.other, access_id=self.other_access.pk, month="2026-12")[
                    "items"
                ]
            )

    def test_file_confirmation_seals_a_separate_object_before_it_is_trusted(self):
        with tenant_context(user_id=self.user.pk):
            row = LmsWorkFile.objects.create(
                access=self.access,
                user=self.user,
                component_id="c1",
                purpose="answer",
                filename="Answer.pdf",
                storage_key=f"lms-work/{self.access.pk}/file1/upload/answer.pdf",
                mime_type="application/pdf",
                size_bytes=9,
            )
        requests = []
        copied = False

        def transport(request):
            nonlocal copied
            requests.append(request)
            if "/ready/" in request.url.path and request.method == "HEAD" and not copied:
                return httpx.Response(404)
            if request.method == "PUT":
                self.assertEqual(request.headers["If-None-Match"], "*")
                self.assertEqual(request.headers["x-ms-source-if-match"], '"etag1"')
                self.assertIn("/upload/", request.headers["x-ms-copy-source"])
                copied = True
                return httpx.Response(202, headers={"x-ms-copy-status": "success"})
            return httpx.Response(
                200,
                headers={
                    "Content-Length": "9",
                    "Content-Type": "application/pdf",
                    "ETag": '"etag1"',
                    "x-ms-copy-status": "success",
                },
            )

        with (
            tenant_context(user_id=self.user.pk),
            patch(
                "core.storage.client",
                side_effect=lambda: httpx.Client(transport=httpx.MockTransport(transport)),
            ),
            patch("core.storage.auth_headers", return_value={}),
            patch("core.storage.blob_url", side_effect=lambda path: "https://storage.example.test/" + path),
            patch(
                "core.storage._sas",
                side_effect=lambda path, *a: "https://storage.example.test/" + path + "?synthetic=1",
            ),
            patch("core.storage.read", return_value=b"%PDF-test"),
        ):
            result = lms_work_files.confirm(user=self.user, access_id=self.access.pk, file_id=row.pk)
            self.assertEqual(result.status, "ready")
            self.assertIn("/ready/", result.storage_key)
            self.assertEqual(
                lms_work_files.confirm(user=self.user, access_id=self.access.pk, file_id=row.pk).pk, row.pk
            )
        self.assertEqual(sum(r.method == "PUT" for r in requests), 1)

    def test_invalid_upload_stays_rejected_and_foreign_files_are_never_signed(self):
        with tenant_context(user_id=self.user.pk):
            row = LmsWorkFile.objects.create(
                access=self.access,
                user=self.user,
                component_id="c1",
                purpose="answer",
                filename="Answer.pdf",
                storage_key=f"lms-work/{self.access.pk}/file2/upload/answer.pdf",
                mime_type="application/pdf",
                size_bytes=10,
            )
        with (
            tenant_context(user_id=self.user.pk),
            patch(
                "apps.learning.lms_work_files.seal",
                return_value=row.storage_key.replace("/upload/", "/ready/"),
            ),
            patch("core.storage.read", return_value=b"<html>bad"),
        ):
            with self.assertRaises(ServiceError) as rejected:
                lms_work_files.confirm(user=self.user, access_id=self.access.pk, file_id=row.pk)
            self.assertEqual(rejected.exception.code, "file_rejected")
            row.refresh_from_db()
            self.assertEqual(row.status, "rejected")
        with patch("core.storage._sas") as sign:
            self.client.force_login(self.other)
            response = self.client.get(
                f"/api/v1/learning/lms/{self.other_access.pk}/work-files/{row.pk}/download"
            )
            self.assertEqual(response.status_code, 404)
            sign.assert_not_called()

    def test_authenticated_multipart_upload_checks_owner_and_size_then_seals_once(self):
        with tenant_context(user_id=self.user.pk):
            row = LmsWorkFile.objects.create(
                access=self.access,
                user=self.user,
                component_id="c1",
                purpose="answer",
                filename="Answer.pdf",
                storage_key=f"lms-work/{self.access.pk}/file3/upload/answer.pdf",
                mime_type="application/pdf",
                size_bytes=9,
            )
        path = f"/api/v1/learning/lms/{self.access.pk}/work-files/{row.pk}/content"
        requests = []

        def transport(request):
            requests.append(request)
            self.assertEqual(request.read(), b"%PDF-test")
            self.assertEqual(request.headers["Content-Length"], "9")
            self.assertEqual(request.headers["Content-Type"], "application/pdf")
            return httpx.Response(201)

        with (
            patch(
                "core.storage.client",
                side_effect=lambda: httpx.Client(transport=httpx.MockTransport(transport)),
            ),
            patch("core.storage.upload_url", return_value="https://storage.example.test/staging"),
            patch(
                "apps.learning.lms_work_files.seal",
                return_value=row.storage_key.replace("/upload/", "/ready/"),
            ),
            patch("apps.learning.lms_work_files.validate_file", return_value=True),
        ):
            bad = self.client.post(path, {"file": SimpleUploadedFile("Answer.pdf", b"bad")})
            self.assertEqual(bad.status_code, 400, bad.content)
            self.assertFalse(requests)
            self.client.force_login(self.other)
            denied = self.client.post(path, {"file": SimpleUploadedFile("Answer.pdf", b"%PDF-test")})
            self.assertEqual(denied.status_code, 404)
            self.assertFalse(requests)
            self.client.force_login(self.user)
            saved = self.client.post(path, {"file": SimpleUploadedFile("Answer.pdf", b"%PDF-test")})
            self.assertEqual(saved.status_code, 200, saved.content)
            self.assertEqual(saved.json()["status"], "ready")
            repeated = self.client.post(path, {"file": SimpleUploadedFile("Answer.pdf", b"%PDF-test")})
            self.assertEqual(repeated.status_code, 200, repeated.content)
        self.assertEqual(len(requests), 1)

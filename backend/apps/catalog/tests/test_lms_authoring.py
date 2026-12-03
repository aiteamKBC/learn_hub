"""Local authoring stays private, scoped and compatible with Source refreshes."""

from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.core.files.uploadedfile import SimpleUploadedFile

from apps.catalog import lms_authoring, lms_materials, lms_overrides, lms_review, lms_review_preview
from apps.learning import lms_services
from apps.learning.lms_models import LmsAttempt, LmsProgress
from apps.learning.lms_work_models import LmsSubmission
from core.errors import ServiceError
from core.tests.base import SchemaTransactionTestCase

from .test_lms_review import LmsReviewTests


class LocalAuthoringTests(SchemaTransactionTestCase):
    setUp = LmsReviewTests.setUp
    source = LmsReviewTests.source

    def edit(self, identity, **changes):
        self.row.refresh_from_db()
        editor = lms_overrides.editor(self.row, identity)
        return lms_overrides.save(
            source_id=self.row.pk,
            expected_version=lms_review.workspace(self.row)["version"],
            scope="component",
            target_id=identity,
            mode="protect",
            source_fingerprint=editor["source_fingerprint"],
            **changes,
        )

    def structure(self, **changes):
        self.row.refresh_from_db()
        return lms_authoring.save(
            source_id=self.row.pk, expected_version=lms_review.workspace(self.row)["version"], **changes
        )

    def test_resaving_frozen_text_does_not_bake_local_edits_into_the_source_base(self):
        for changes in [
            {"settings": {"readingContent": "Local frozen edit"}},
            {"title": "Renamed frozen activity"},
            {"reset_fields": ["readingContent"]},
        ]:
            self.row.refresh_from_db()
            editor = lms_overrides.editor(self.row, "c1")
            lms_overrides.save(
                source_id=self.row.pk,
                expected_version=lms_review.workspace(self.row)["version"],
                scope="component",
                target_id="c1",
                mode="freeze",
                source_fingerprint=editor["source_fingerprint"],
                **changes,
            )
        self.row.refresh_from_db()
        self.assertIn("Original lesson", lms_overrides.editor(self.row, "c1")["settings"]["readingContent"])

    def test_quiz_image_upload_is_scoped_and_source_answer_keys_stay_private(self):
        client = MagicMock()
        client.__enter__.return_value = client
        with (
            patch.object(lms_materials.storage, "configured", return_value=True),
            patch.object(lms_materials.storage, "client", return_value=client),
            patch.object(
                lms_materials.storage, "upload_url", return_value="https://local.example.test/upload"
            ),
        ):
            lms_materials.upload(
                source_id=self.row.pk,
                component_id="c2",
                expected_version=0,
                file=SimpleUploadedFile("diagram.png", b"\x89PNG\r\n\x1a\nprivate image"),
            )
        self.row.refresh_from_db()
        editor = lms_overrides.editor(self.row, "c2")
        image = editor["assets"][0]
        editor["questions"][0]["image_url"] = image["uri"]
        self.edit("c2", question_edits=editor["questions"])
        preview = lms_review_preview.component(self.row.pk, "c2")
        question = preview["quiz"]["questions"][0]
        self.assertEqual(question["imageAssetId"], image["id"])
        self.assertTrue(question["imageUrl"].endswith("/images/" + image["id"]))
        self.assertNotIn("isCorrect", str(preview["quiz"]))
        self.assertNotIn("storage_key", str(preview))
        with self.assertRaises(ServiceError) as blocked:
            lms_materials.change(
                source_id=self.row.pk,
                component_id="c2",
                expected_version=2,
                asset_id=image["id"],
                operation="remove",
            )
        self.assertEqual(blocked.exception.code, "file_in_use")

    def test_new_admin_authoring_routes_deny_learner_role(self):
        self.client.force_login(self.learner)
        root = f"/api/v1/console/lms-sources/{self.row.pk}/review"
        for path, data in [
            ("/structure", {"expected_version": 0, "operation": "add_week", "title": "Denied"}),
            ("/activities/c1/files", {"expected_version": 0, "operation": "restore_source"}),
            ("/activities/c1/try-response", {"fingerprint": "a" * 64, "answers": {}}),
        ]:
            self.assertEqual(
                self.client.post(root + path, data=data, content_type="application/json").status_code, 403
            )

    def test_separate_fields_follow_unedited_source_and_reset_individually(self):
        self.payload["components"][0]["settings"].update(
            transcript="Source transcript", postWatchTask="Source task"
        )
        self.edit("c1", settings={"transcript": "Local transcript"})
        self.payload["components"][0]["settings"].update(
            transcript="Updated transcript", postWatchTask="Updated task"
        )
        self.row.refresh_from_db()
        editor = lms_overrides.editor(self.row, "c1")
        self.assertEqual(editor["settings"]["transcript"], "Local transcript")
        self.assertEqual(editor["settings"]["postWatchTask"], "Updated task")
        self.assertTrue(next(c for c in editor["changes"] if c["key"] == "transcript")["source_changed"])
        self.assertNotIn("Updated task", str(self.row.mapping_info))
        self.edit("c1", reset_fields=["transcript"])
        self.row.refresh_from_db()
        self.assertEqual(lms_overrides.editor(self.row, "c1")["settings"]["transcript"], "Updated transcript")

    def test_local_structure_is_private_can_move_and_retains_new_source_items(self):
        state = self.structure(operation="add_week", title="Practice week")
        week = next(w["id"] for w in state["weeks"] if w["origin"] == "local")
        state = self.structure(operation="add_component", week_id=week, title="Local reading", kind="reading")
        identity = next(c["id"] for c in state["activities"] if c["origin"] == "local")
        self.edit(identity, settings={"readingContent": "Our own lesson"})
        self.row.refresh_from_db()
        normal = SimpleNamespace(source_course=self.row, revision=self.row.latest_revision)
        with self.assertRaises(ServiceError):
            lms_services.component_for(normal, identity)
        item = lms_services.component_for(lms_review_preview.context(self.row), identity)
        self.assertIn("Our own lesson", lms_services.activity_body(item))
        self.assertTrue(item["source_revision"])
        self.structure(operation="move_component", target_id="c1", week_id=week)
        self.structure(operation="order_components", week_id=week, order=[identity, "c1"])
        self.structure(operation="order_weeks", order=[week, "w1"])
        self.payload["components"].append(
            {**deepcopy(self.payload["components"][0]), "id": "new-source", "display_order": 100}
        )
        self.row.refresh_from_db()
        outline = lms_review.outline(self.row)
        self.assertEqual(outline["weeks"][0]["id"], week)
        self.assertEqual([c["id"] for c in outline["components"] if c["week_id"] == week], [identity, "c1"])
        self.assertIn("new-source", {c["id"] for c in outline["components"]})
        self.assertEqual(self.payload["components"][0]["week_id"], "w1")

    def test_structure_rejects_foreign_missing_and_duplicate_ids_and_old_versions(self):
        for changes in [
            dict(operation="move_component", target_id="other", week_id="w1"),
            dict(operation="order_components", week_id="w1", order=["c1", "c1"]),
            dict(operation="order_weeks", order=["foreign"]),
            dict(operation="add_component", week_id="foreign", title="Test", kind="reading"),
        ]:
            with self.assertRaises(ServiceError):
                self.structure(**changes)
        self.structure(operation="add_week", title="New")
        with self.assertRaises(ServiceError):
            lms_authoring.save(source_id=self.row.pk, expected_version=0, operation="add_week", title="Stale")

    def test_quiz_add_delete_questions_options_and_grade_demo_without_records(self):
        editor = lms_overrides.editor(self.row, "c2")
        original = deepcopy(editor["questions"][0])
        original["answers"] = [
            original["answers"][0],
            {"id": "LOCAL-A-new", "text": "Another wrong choice", "is_correct": False},
        ]
        new = {
            "id": "LOCAL-Q-new",
            "text": "New question",
            "type": "single_choice",
            "points": 2,
            "answers": [
                {"id": "LOCAL-A-right", "text": "Yes", "is_correct": True},
                {"id": "LOCAL-A-wrong", "text": "No", "is_correct": False},
            ],
        }
        self.edit("c2", question_edits=[original, new])
        preview = lms_review_preview.component(self.row.pk, "c2")
        self.assertEqual(len(preview["quiz"]["questions"]), 2)
        self.assertNotIn("isCorrect", str(preview["quiz"]))
        result = lms_review_preview.try_quiz(
            self.row.pk,
            "c2",
            fingerprint=preview["quiz_fingerprint"],
            answers={"1": 11, "LOCAL-Q-new": "LOCAL-A-right"},
        )
        self.assertEqual(result["grade_pct"], 100)
        self.edit("c2", question_edits=[new])
        self.assertEqual(len(lms_review_preview.component(self.row.pk, "c2")["quiz"]["questions"]), 1)
        self.assertEqual(len(self.payload["quizzes"][0]["questions"]), 1)
        self.assertFalse(LmsAttempt.objects.exists())
        self.assertFalse(LmsProgress.objects.exists())

    def test_local_quiz_starts_empty_then_accepts_authored_native_questions(self):
        state = self.structure(operation="add_component", week_id="w1", title="Our quiz", kind="quiz")
        identity = next(c["id"] for c in state["activities"] if c["origin"] == "local")
        self.row.refresh_from_db()
        questions = lms_overrides.editor(self.row, "c2")["questions"]
        questions[0]["id"] = "LOCAL-Q-1"
        for index, option in enumerate(questions[0]["answers"]):
            option["id"] = "LOCAL-A-" + str(index)
        self.edit(identity, question_edits=questions)
        self.assertEqual(
            lms_review_preview.component(self.row.pk, identity)["quiz"]["questions"][0]["id"], "LOCAL-Q-1"
        )

    def test_upload_private_draft_association_replacement_and_restore(self):
        self.client.force_login(self.staff)
        base = f"/api/v1/console/lms-sources/{self.row.pk}/review/activities/c1"
        client = MagicMock()
        client.__enter__.return_value = client
        with (
            patch.object(lms_materials.storage, "configured", return_value=True),
            patch.object(lms_materials.storage, "client", return_value=client),
            patch.object(
                lms_materials.storage, "upload_url", return_value="https://local.example.test/upload"
            ),
        ):
            response = self.client.post(
                base + "/upload",
                {
                    "expected_version": 0,
                    "file": SimpleUploadedFile("lesson.pdf", b"%PDF-1.4\nprivate material"),
                },
            )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertFalse(response.json()["is_public"])
        self.row.refresh_from_db()
        item = lms_services.component_for(lms_review_preview.context(self.row), "c1")
        asset = item["assets"][0]
        self.assertEqual(asset["origin"], "local")
        self.assertNotIn("?", asset["uri"])
        with patch.object(lms_materials.storage, "_sas", return_value="https://local.example.test/read"):
            grant = self.client.get(base + "/assets/" + asset["id"])
        self.assertEqual(grant.status_code, 200, grant.content)
        with self.assertRaises(ServiceError):
            lms_materials.grant(self.row, "c2", asset)
        self.assertFalse(self.payload["components"][0]["assets"])
        response = self.client.post(
            base + "/files",
            data={"expected_version": response.json()["version"], "operation": "restore_source"},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(self.client.get(base + "/assets/" + asset["id"]).status_code, 404)
        self.client.force_login(self.learner)
        self.assertEqual(
            self.client.post(
                base + "/upload", {"expected_version": 2, "file": SimpleUploadedFile("lesson.pdf", b"%PDF-")}
            ).status_code,
            403,
        )

    def test_readiness_checks_locally_edited_assessment_instead_of_source_count(self):
        from apps.catalog.lms_readiness import review

        self.payload["components"][0]["has_body"] = True
        self.payload["components"][1]["quiz_summary"] = {"question_count": 0}
        questions = lms_overrides.editor(self.row, "c2")["questions"]
        questions[0]["text"] = "Our edited assessment"
        self.edit("c2", question_edits=questions)
        self.row.refresh_from_db()
        self.row.mapping_info["content_overrides"] = lms_overrides.rules(self.row, draft=True)
        errors, _ = review(self.row, self.row.latest_revision)
        self.assertNotIn("missing_quiz:c2", errors)
        self.assertNotIn("invalid_quiz:c2", errors)

    def test_bad_files_rejected_before_storage_and_foreign_quiz_images_rejected(self):
        with patch.object(lms_materials.storage, "client") as client:
            with self.assertRaises(ServiceError):
                lms_materials.upload(
                    source_id=self.row.pk,
                    component_id="c1",
                    expected_version=0,
                    file=SimpleUploadedFile("lesson.pdf", b"not a pdf"),
                )
            client.assert_not_called()
        editor = lms_overrides.editor(self.row, "c2")
        editor["questions"][0]["image_url"] = "/learnhub-materials/foreign/image.png"
        with self.assertRaises(ServiceError):
            self.edit("c2", question_edits=editor["questions"])

    def test_local_activity_can_publish_and_remains_subject_to_purchased_selection(self):
        self.payload["components"][0]["has_body"] = True
        self.payload["components"][1]["quiz_summary"] = {"question_count": 1, "limit_attempts": False}
        state = self.structure(
            operation="add_component", week_id="w1", title="Extra practice", kind="reading"
        )
        identity = next(item["id"] for item in state["activities"] if item["origin"] == "local")
        state = self.edit(identity, settings={"readingContent": "Our extra practice"})
        state["data"]["cash_price"] = "free"
        state = lms_review.save_draft(
            source_id=self.row.pk,
            expected_version=state["version"],
            base_signature=state["base_signature"],
            source_fingerprint=state["source_fingerprint"],
            data=state["data"],
        )
        lms_review.publish(
            source_id=self.row.pk,
            expected_version=state["version"],
            actor=self.staff,
            reason="Reviewed local extra practice",
        )
        self.row.refresh_from_db()
        self.assertTrue(self.row.is_public)
        self.assertEqual(self.row.course.lecture_count, 3)
        normal = SimpleNamespace(source_course=self.row, revision=self.row.latest_revision)
        with patch("apps.learning.lms_sale_access.selection", return_value=None):
            self.assertIn(
                "Our extra practice", lms_services.activity_body(lms_services.component_for(normal, identity))
            )
        with patch("apps.learning.lms_sale_access.selection", return_value={"c1"}):
            with self.assertRaises(ServiceError):
                lms_services.component_for(normal, identity)
        self.assertNotIn(identity, {item["id"] for item in self.payload["components"]})

    def test_assignment_topics_and_real_demo_checks_are_private_and_stateless(self):
        from apps.learning.lms_work_rules import engine

        self.payload["components"][0].update(
            type="assignment",
            source_revision="source-v1",
            work_requirements={
                "engine": engine(),
                "topics": [
                    {
                        "id": "1",
                        "name": "Source topic",
                        "question": "Source question",
                        "instructions": "Source instructions",
                        "resources": [],
                    }
                ],
                "ksbs": [{"code": "K1", "title": "Knowledge", "description": ""}],
            },
        )
        self.edit(
            "c1",
            topic_edits=[
                {
                    "id": "1",
                    "name": "Local topic",
                    "question": "Our local question",
                    "instructions": "Our instructions",
                }
            ],
        )
        preview = lms_review_preview.component(self.row.pk, "c1")
        self.assertEqual(preview["response"]["topics"][0]["name"], "Local topic")
        result = lms_review_preview.try_response(
            self.row.pk, "c1", answers={}, fingerprint=preview["response"]["fingerprint"]
        )
        self.assertTrue(result["checks"])
        self.assertTrue(any(not check["passed"] for check in result["checks"]))
        self.assertFalse(result["saved_submission"])
        self.assertFalse(LmsSubmission.objects.exists())
        self.row.refresh_from_db()
        changed = lms_services.component_for(lms_review_preview.context(self.row), "c1")
        self.assertNotEqual(changed["source_revision"], "source-v1")
        self.assertEqual(
            self.payload["components"][0]["work_requirements"]["topics"][0]["name"], "Source topic"
        )

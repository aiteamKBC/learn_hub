"""Paid stage IDs gate Source content without cloning or resetting learner work."""

from copy import deepcopy
from unittest.mock import patch

from django.utils import timezone

from apps.catalog.lms_live import LIVE_MARKER
from apps.catalog.lms_models import LmsConnection, LmsContentRevision, LmsCourse
from apps.catalog.models import Course, CourseVersion
from apps.commerce import instalments
from apps.commerce.models import CourseInstalmentPurchase, Currency
from apps.identity.models import User
from apps.learning import lms_sale_access, lms_services
from apps.learning.lms_models import LmsAccess, LmsProgress
from apps.learning.lms_sale_models import LmsSaleBinding
from core.errors import ServiceError
from core.tenancy import tenant_context
from core.tests.base import SchemaTransactionTestCase


class ScopedSourceSalesTests(SchemaTransactionTestCase):
    def setUp(self):
        self.staff = User.objects.create_user("parts-staff@example.test", "x", is_staff=True)
        self.user = User.objects.create_user("parts-student@example.test", "x")
        self.other = User.objects.create_user("parts-other@example.test", "x")
        with tenant_context(staff=True):
            self.course = Course.objects.create(
                title="Source references",
                slug="parts",
                ownership="platform",
                status="published",
                created_by=self.staff,
            )
            version = CourseVersion.objects.create(course=self.course, number=1, status="published")
            self.course.live_version = version
            self.course.save()
            connection = LmsConnection.objects.create(source_id="parts-test")
            self.material = LmsCourse.objects.create(
                connection=connection,
                external_id="module-parts",
                source_title="Source references",
                course=self.course,
                delivery_kind="recorded",
                source_present=True,
                is_public=True,
                mapping_info={
                    "bunny_verification": {
                        "eligible": True,
                        "collections": [
                            {
                                "library_id": "798153",
                                "collection_id": "11111111-1111-1111-1111-111111111111",
                                "video_count": 1,
                            }
                        ],
                    }
                },
            )
            self.revision = LmsContentRevision.objects.create(
                source_course=self.material,
                fingerprint=LIVE_MARKER,
                payload={"storage": LIVE_MARKER, "module_id": "module-parts"},
                source_as_of=timezone.now(),
                supported=True,
            )
            self.material.latest_revision = self.material.published_revision = self.revision
            self.material.save()
            Currency.objects.get_or_create(code="GBP", defaults={"name": "Pounds", "is_active": True})
        self.outline = {
            "weeks": [{"id": "w", "title": "Source week", "display_order": 1}],
            "components": [
                {
                    "id": "reading",
                    "title": "Required reading",
                    "type": "reading",
                    "expected_otjh": "1",
                    "week_id": "w",
                    "display_order": 1,
                    "settings": {},
                },
                {
                    "id": "quiz",
                    "title": "Required quiz",
                    "type": "quiz",
                    "expected_otjh": "1",
                    "week_id": "w",
                    "display_order": 2,
                    "settings": {},
                },
            ],
        }
        self.scope = {
            "source_course_id": str(self.material.pk),
            "source_revision_id": str(self.revision.pk),
            "course_id": str(self.course.pk),
            "delivery": {
                "module_id": "module-parts",
                "group_id": None,
                "cohort_id": None,
                "schedule_module_id": "module-parts",
                "delivery_kind": "recorded",
                "start_date": None,
                "end_date": None,
                "approved": True,
            },
        }
        for target, result in (
            ("apps.catalog.lms_selection.references", (self.material, self.outline)),
            ("apps.catalog.lms_selection.approved_scope", self.scope),
            ("apps.learning.lms_services.content_outline", self.outline),
        ):
            reader = patch(target, side_effect=lambda *a, _value=result, **kw: deepcopy(_value))
            reader.start()
            self.addCleanup(reader.stop)
        with tenant_context(staff=True):
            self.plan = instalments.configure_plan(
                course=self.course,
                currency="GBP",
                total_minor=2000,
                count=2,
                schedule_start=timezone.localdate(),
                early_release="immediate",
                retry_count=0,
                retry_interval_days=1,
                enabled=True,
                stages=[
                    {
                        "title": "Stage A",
                        "lecture_keys": ["reading"],
                        "instalment_numbers": [1],
                        "release_month": 1,
                    },
                    {
                        "title": "Stage B",
                        "lecture_keys": ["quiz"],
                        "instalment_numbers": [2],
                        "release_month": 2,
                    },
                ],
            )

    def start(self, user=None):
        user = user or self.user
        with tenant_context(user_id=user.pk):
            result = instalments.start_purchase(user=user, course=self.course)
            return CourseInstalmentPurchase.objects.get(pk=result["purchase_id"])

    def pay(self, purchase, number):
        with tenant_context(user_id=purchase.user_id):
            row = purchase.instalments.get(number=number)
            instalments.instalment_paid(
                instalment_id=row.pk,
                payment_reference=f"isolated-parts-{row.pk}",
                amount_minor=row.amount_minor,
                currency="GBP",
            )

    def test_pending_stage_is_not_a_full_source_right_and_only_its_paid_ids_can_be_read(self):
        purchase = self.start()
        with tenant_context(user_id=self.user.pk):
            access = LmsAccess.objects.get(user=self.user)
            with self.assertRaises(ServiceError):
                lms_services.access_for(self.user, access.pk)
        self.pay(purchase, 1)
        with tenant_context(user_id=self.user.pk):
            access = lms_services.access_for(self.user, access.pk)
            self.assertEqual(lms_sale_access.selection(access), {"reading"})
            with (
                patch("apps.learning.lms_services.read_live") as reader,
                self.assertRaises(ServiceError) as denied,
            ):
                lms_services.component_for(access, "quiz")
            self.assertEqual(denied.exception.status, 404)
            reader.assert_not_called()
            player = lms_services.player(access)
            self.assertEqual([row["locked"] for row in player["weeks"][0]["components"]], [False, True])
            binding = LmsSaleBinding.objects.get(access=access)
            self.assertNotIn("components", binding.scope)
            self.assertEqual(binding.scope["source_course_id"], str(self.material.pk))

    def test_all_paid_unlocks_the_current_full_module_and_retains_existing_progress(self):
        purchase = self.start()
        self.pay(purchase, 1)
        with tenant_context(user_id=self.user.pk):
            access = LmsAccess.objects.get(user=self.user)
            progress = LmsProgress.objects.create(
                access=access,
                revision=self.revision,
                user=self.user,
                component_id="reading",
                response="Owned saved notes",
                completed_at=timezone.now(),
            )
        self.pay(purchase, 2)
        with tenant_context(user_id=self.user.pk):
            access = lms_services.access_for(self.user, access.pk)
            self.assertIsNone(lms_sale_access.selection(access))
            lms_sale_access.assert_component(access, "newly-uploaded-source-activity")
            self.assertEqual(LmsProgress.objects.get(pk=progress.pk).response, "Owned saved notes")
            self.assertEqual(LmsAccess.objects.filter(user=self.user).count(), 1)

    def test_another_unpaid_student_does_not_block_the_first_students_paid_stage(self):
        first = self.start()
        self.start(self.other)
        self.pay(first, 1)
        with tenant_context(user_id=self.user.pk):
            access = LmsAccess.objects.get(user=self.user)
            self.assertEqual(lms_sale_access.selection(access), {"reading"})
        with tenant_context(user_id=self.other.pk):
            self.assertFalse(LmsSaleBinding.objects.filter(access=access).exists())

    def test_expiry_revocation_and_source_delivery_change_fail_closed_without_deleting_history(self):
        purchase = self.start()
        self.pay(purchase, 1)
        with tenant_context(user_id=self.user.pk):
            access = LmsAccess.objects.get(user=self.user)
            purchase.access_expires_at = timezone.now()
            purchase.save()
            self.assertEqual(lms_sale_access.selection(access, refresh=True), set())
            purchase.access_expires_at = None
            purchase.save()
            access.entitlement_scope["group_id"] = "another-group"
            access.save()
            with self.assertRaises(ServiceError):
                lms_sale_access.selection(access, refresh=True)
            self.assertEqual(LmsSaleBinding.objects.filter(access=access).count(), 1)

    def test_changed_plan_identity_is_rejected_before_a_purchase_is_created(self):
        with (
            tenant_context(user_id=self.user.pk),
            patch(
                "apps.catalog.lms_selection.approved_scope",
                return_value={**self.scope, "source_course_id": str(self.course.pk)},
            ),
        ):
            with self.assertRaises(ServiceError):
                instalments.start_purchase(user=self.user, course=self.course)
            self.assertFalse(CourseInstalmentPurchase.objects.filter(user=self.user).exists())

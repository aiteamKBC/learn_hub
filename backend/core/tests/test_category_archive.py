"""Category archive, recovery and guarded removal without changing course access."""

from apps.catalog import services as catalog
from apps.catalog.models import Category, Course
from apps.platform.models import AuditLog
from core.tenancy import tenant_context
from core.tests import factories as f
from core.tests.base import SchemaTransactionTestCase

API = "/api/v1/console/categories"


class CategoryArchiveTests(SchemaTransactionTestCase):
    def setUp(self):
        self.staff, self.teacher, self.learner, _ = f.users()
        self.category = Category.objects.create(
            name="Development",
            slug="development",
            icon="code",
            description="Build useful skills",
            sort_order=1,
        )
        self.client.force_login(self.staff)

    def action(self, action, category=None):
        return self.client.post(
            f"{API}/{(category or self.category).id}/{action}", content_type="application/json"
        )

    def archive_rows(self):
        response = self.client.get(API + "/archive")
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()

    def public_rows(self):
        return self.client.get("/api/v1/catalog/categories").json()

    def course(self):
        with tenant_context(staff=True):
            return catalog.create_course(
                title="Practical skills",
                slug="practical-skills",
                ownership="platform",
                created_by=self.staff,
                category_id=self.category.id,
            )

    def test_archive_and_restore_invalidate_warmed_home_cards_and_preserve_courses(self):
        course = self.course()
        self.assertEqual(self.public_rows()[0]["slug"], "development")
        self.assertEqual(self.action("archive").status_code, 200)
        self.assertEqual(self.public_rows(), [])
        self.assertEqual(self.client.get(API).json(), [])
        row = self.archive_rows()[0]
        self.assertFalse(row["can_delete"])
        self.assertTrue(row["can_restore"])
        self.assertEqual(row["course_count"], 1)
        self.assertEqual(self.action("restore").status_code, 200)
        self.assertEqual(self.archive_rows(), [])
        self.assertEqual(self.public_rows()[0]["description"], "Build useful skills")
        self.category.refresh_from_db()
        self.assertIsNone(self.category.archived_at)
        with tenant_context(staff=True):
            course.refresh_from_db()
            self.assertEqual((course.category_id, course.status), (self.category.id, "draft"))
            self.assertEqual(
                AuditLog.objects.filter(action__in=["category.archive", "category.restore"]).count(), 2
            )

    def test_restore_retains_hidden_visibility_and_appends_to_current_order(self):
        self.category.is_active = False
        self.category.save()
        self.action("archive")
        Category.objects.create(name="Business", slug="business", sort_order=8)
        self.assertEqual(self.action("restore").status_code, 200)
        self.category.refresh_from_db()
        self.assertFalse(self.category.is_active)
        self.assertEqual(self.category.sort_order, 9)
        self.assertEqual([row["slug"] for row in self.public_rows()], ["business"])

    def test_delete_requires_archive_and_retains_the_record_for_history(self):
        self.assertEqual(self.client.delete(f"{API}/{self.category.id}").status_code, 400)
        self.action("archive")
        self.assertTrue(self.archive_rows()[0]["can_delete"])
        self.assertEqual(self.client.delete(f"{API}/{self.category.id}").status_code, 200)
        self.category.refresh_from_db()
        self.assertIsNotNone(self.category.deleted_at)
        self.assertEqual(self.archive_rows(), [])
        self.assertEqual(self.client.get(API).json(), [])
        self.assertEqual(self.public_rows(), [])
        self.assertEqual(self.action("restore").status_code, 404)
        self.assertEqual(self.client.delete(f"{API}/{self.category.id}").status_code, 404)
        with tenant_context(staff=True):
            self.assertTrue(AuditLog.objects.filter(action="category.delete").exists())

    def test_delete_rejects_any_course_reference_including_removed_courses(self):
        course = self.course()
        self.action("archive")
        self.assertEqual(
            self.client.delete(f"{API}/{self.category.id}").json()["error"]["code"], "category_has_courses"
        )
        with tenant_context(staff=True):
            catalog.staff_delete(course=course)
        self.assertEqual(self.archive_rows()[0]["course_count"], 0)
        self.assertFalse(self.archive_rows()[0]["can_delete"])
        self.assertEqual(self.client.delete(f"{API}/{self.category.id}").status_code, 400)
        self.category.refresh_from_db()
        self.assertIsNone(self.category.deleted_at)
        with tenant_context(staff=True):
            self.assertEqual(Course.objects.filter(category=self.category).count(), 1)

    def test_parent_and_child_actions_keep_the_tree_recoverable(self):
        child = Category.objects.create(name="Python", slug="python", parent=self.category)
        self.assertEqual(self.action("archive").json()["error"]["code"], "category_has_children")
        self.assertEqual(self.action("archive", child).status_code, 200)
        self.assertEqual(self.action("archive").status_code, 200)
        rows = {row["id"]: row for row in self.archive_rows()}
        self.assertFalse(rows[str(child.id)]["can_restore"])
        self.assertFalse(rows[str(self.category.id)]["can_delete"])
        self.assertEqual(self.action("restore", child).status_code, 400)
        self.assertEqual(self.client.delete(f"{API}/{self.category.id}").status_code, 400)
        self.assertEqual(self.action("restore").status_code, 200)
        self.assertEqual(self.action("restore", child).status_code, 200)
        self.assertEqual(self.archive_rows(), [])

    def test_archived_categories_cannot_get_new_courses_or_subcategories(self):
        self.action("archive")
        response = self.client.post(
            API, data={"name": "Python", "parent_id": str(self.category.id)}, content_type="application/json"
        )
        self.assertEqual(response.status_code, 400)
        response = self.client.post(
            "/api/v1/console/courses/company",
            data={"title": "New course", "category_id": str(self.category.id)},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            self.client.patch(
                f"{API}/{self.category.id}", data={"is_active": True}, content_type="application/json"
            ).status_code,
            400,
        )

    def test_reordering_uses_only_current_siblings(self):
        self.action("archive")
        current = Category.objects.create(name="Business", slug="business", sort_order=2)
        response = self.client.post(
            API + "/reorder", data={"ids": [str(current.id)]}, content_type="application/json"
        )
        self.assertEqual(response.status_code, 200)
        response = self.client.post(
            API + "/reorder",
            data={"ids": [str(current.id), str(self.category.id)]},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)

    def test_non_staff_cannot_list_or_mutate_the_archive(self):
        self.action("archive")
        for user in [self.teacher, self.learner]:
            self.client.force_login(user)
            self.assertEqual(self.client.get(API + "/archive").status_code, 403)
            self.assertEqual(self.action("archive").status_code, 403)
            self.assertEqual(self.action("restore").status_code, 403)
            self.assertEqual(self.client.delete(f"{API}/{self.category.id}").status_code, 403)
        self.category.refresh_from_db()
        self.assertIsNone(self.category.deleted_at)

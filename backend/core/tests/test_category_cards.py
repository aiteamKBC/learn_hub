"""Home cards read staff-authored copy, with immediate cache updates and no role leaks."""

from apps.catalog.models import Category
from core.tests import factories as f
from core.tests.base import SchemaTransactionTestCase


class CategoryCardsTests(SchemaTransactionTestCase):
    def setUp(self):
        self.staff, _, self.learner, _ = f.users()
        self.category = Category.objects.create(name="Development", slug="development", sort_order=1)

    def public_cards(self):
        return self.client.get("/api/v1/catalog/categories").json()

    def update(self, **values):
        return self.client.patch(
            f"/api/v1/console/categories/{self.category.id}", data=values, content_type="application/json"
        )

    def test_staff_copy_is_public_and_renaming_retains_the_destination(self):
        self.assertIsNone(self.public_cards()[0]["description"])
        self.client.force_login(self.staff)
        response = self.update(name="Software skills", icon="code", description="<b>Build real projects</b>")
        self.assertEqual(response.status_code, 200)
        self.client.logout()
        card = self.public_cards()[0]
        self.assertEqual(
            (card["name"], card["description"], card["icon"], card["slug"]),
            ("Software skills", "Build real projects", "code", "development"),
        )
        self.client.force_login(self.staff)
        rows = self.client.get("/api/v1/console/categories").json()
        self.assertEqual(rows[0]["description"], card["description"])

    def test_blank_description_and_hidden_category_clear_warmed_public_cache(self):
        self.client.force_login(self.staff)
        self.update(description="Custom copy")
        self.client.logout()
        self.assertEqual(self.public_cards()[0]["description"], "Custom copy")
        self.client.force_login(self.staff)
        self.assertEqual(self.update(description="").status_code, 200)
        self.client.logout()
        self.assertEqual(self.public_cards()[0]["description"], "")
        self.client.force_login(self.staff)
        self.update(is_active=False)
        self.client.logout()
        self.assertEqual(self.public_cards(), [])

    def test_reorder_invalidates_the_warmed_public_category_cache(self):
        second = Category.objects.create(name="Business", slug="business", sort_order=2)
        self.assertEqual([row["slug"] for row in self.public_cards()], ["development", "business"])
        self.client.force_login(self.staff)
        response = self.client.post(
            "/api/v1/console/categories/reorder",
            data={"ids": [str(second.id), str(self.category.id)]},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.client.logout()
        self.assertEqual([row["slug"] for row in self.public_cards()], ["business", "development"])

    def test_new_card_copy_is_saved_and_length_is_validated(self):
        self.client.force_login(self.staff)
        response = self.client.post(
            "/api/v1/console/categories",
            data={"name": "Care", "description": "Support people safely"},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Category.objects.get(pk=response.json()["id"]).description, "Support people safely")
        self.assertEqual(self.update(description="x" * 241).status_code, 422)
        self.category.refresh_from_db()
        self.assertIsNone(self.category.description)

    def test_learners_cannot_change_card_content_or_order(self):
        self.client.force_login(self.learner)
        self.assertEqual(self.update(description="Unauthorised").status_code, 403)
        response = self.client.post(
            "/api/v1/console/categories/reorder",
            data={"ids": [str(self.category.id)]},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)
        self.category.refresh_from_db()
        self.assertIsNone(self.category.description)

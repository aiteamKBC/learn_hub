from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from django.test import SimpleTestCase, override_settings


@override_settings(MIDDLEWARE=[])
class PublicCurriculumTests(SimpleTestCase):
    def test_public_curriculum_uses_published_stages_and_excludes_hidden_content(self):
        source_id = uuid4()
        course_id = uuid4()
        source = SimpleNamespace(
            pk=source_id,
            published_revision=object(),
            mapping_info={
                "review_workspace": {
                    "base_data": {
                        "bundles": [
                            {"offer_id": "stage-a", "title": "Stage A", "component_ids": ["a", "hidden"]}
                        ]
                    },
                    "data": {"bundles": [{"title": "Unpublished draft", "component_ids": ["a"]}]},
                }
            },
        )
        outline = {
            "weeks": [{"id": "w", "title": "Week One"}],
            "components": [
                {
                    "id": "a",
                    "week_id": "w",
                    "title": "First activity",
                    "type": "reading",
                    "settings": {"secret": "private"},
                },
                {
                    "id": "hidden",
                    "week_id": "w",
                    "title": "Hidden activity",
                    "type": "reading",
                    "local_hidden": True,
                },
                {"id": "b", "week_id": "w", "title": "Other activity", "type": "quiz"},
            ],
        }
        offer = SimpleNamespace(component_ids=["a"], token_price=3)
        with (
            patch("apps.learning.lms_sale_api.LmsCourse.objects.filter") as sources,
            patch("apps.learning.lms_sale_api.LmsTokenOffer.objects.filter") as offers,
            patch("apps.learning.lms_services.content_outline", return_value=outline),
        ):
            sources.return_value.select_related.return_value.__getitem__.return_value = [source]
            offers.return_value.only.return_value = [offer]
            response = self.client.get(f"/api/v1/learning/lms-offers/{course_id}/curriculum")
        self.assertEqual(response.status_code, 200, response.content)
        result = response.json()
        self.assertEqual([stage["title"] for stage in result["stages"]], ["Stage A", "Other course content"])
        self.assertEqual(result["stages"][0]["sections"][0]["activities"][0]["token_price"], 3)
        self.assertNotIn("hidden", str(result).lower())
        self.assertNotIn("private", str(result))
        self.assertNotIn("Unpublished draft", str(result))

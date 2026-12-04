import hashlib
import io

from django.core.cache import cache
from django.test import RequestFactory, SimpleTestCase, TestCase
from PIL import Image

from apps.catalog.cover_images import response
from apps.catalog.models import CatalogueImage
from core.errors import ServiceError


class CoverImagesTests(TestCase):
    def setUp(self):
        output = io.BytesIO()
        Image.new("RGB", (1600, 1000), "#7359ab").save(output, format="WEBP")
        self.raw = output.getvalue()
        self.image = CatalogueImage.objects.create(
            content=self.raw, mime="image/webp", digest=hashlib.sha256(self.raw).hexdigest()
        )
        self.request = RequestFactory().get("/image")

    def test_small_variant_preserves_ratio_and_original_bytes(self):
        result = response(self.request, self.image.pk, 640)
        with Image.open(io.BytesIO(result.content)) as picture:
            self.assertEqual(picture.size, (640, 400))
        self.image.refresh_from_db()
        self.assertEqual(bytes(self.image.content), self.raw)
        self.assertEqual(response(self.request, self.image.pk).content, self.raw)

    def test_warm_variant_and_conditional_response_do_not_query_database(self):
        first = response(self.request, self.image.pk, 320)
        request = RequestFactory().get("/image", HTTP_IF_NONE_MATCH=first["ETag"])
        with self.assertNumQueries(0):
            result = response(request, self.image.pk, 320)
        self.assertEqual(result.status_code, 304)
        self.assertEqual(result["ETag"], first["ETag"])
        cache.delete(f"catalogue-cover:v1:{self.image.pk}:320")

    def test_unsupported_width_cannot_create_unbounded_variants(self):
        with self.assertRaises(ServiceError):
            response(self.request, self.image.pk, 99999)


class SourceCoverBudgetTests(SimpleTestCase):
    def test_unavailable_cover_does_not_retry_and_block_content_workers(self):
        import httpx

        from apps.catalog.lms_live import LiveSource
        from apps.catalog.lms_source import SourceError

        from .test_lms_mirror import CONFIG

        calls = []

        def unavailable(request):
            calls.append(request)
            return httpx.Response(503, json={})

        with LiveSource(
            CONFIG, transport=httpx.MockTransport(unavailable), timeout=5, max_attempts=1
        ) as source:
            with self.assertRaises(SourceError):
                source.cover("m1")
            self.assertEqual(source.metrics.retries, 0)
        self.assertEqual(len(calls), 1)

"""Small immutable catalogue-cover variants; original artwork stays unchanged."""

import hashlib
import io

from django.core.cache import cache
from django.http import HttpResponse, HttpResponseNotModified
from django.shortcuts import get_object_or_404
from django.utils.http import parse_etags
from PIL import Image
from redis.exceptions import RedisError

from core.errors import ServiceError

from .models import CatalogueImage


def response(request, image_id, width=None):
    if width is not None and width not in {320, 640, 960, 1920}:
        raise ServiceError("invalid_image_width", "Choose a supported cover size.")
    key = f"catalogue-cover:v1:{image_id}:{width or 'original'}"
    try:
        value = cache.get(key)
    except (RedisError, OSError):
        value = None
    if value is None:
        image = get_object_or_404(CatalogueImage, pk=image_id)
        content, mime = bytes(image.content), image.mime
        if width:
            with Image.open(io.BytesIO(content)) as picture:
                if picture.width > width:
                    picture.thumbnail((width, 1920))
                    output = io.BytesIO()
                    picture.convert("RGB").save(output, format="WEBP", quality=88, method=4)
                    content, mime = output.getvalue(), "image/webp"
        value = (content, mime, '"' + hashlib.sha256(content).hexdigest() + '"')
        try:
            cache.set(key, value, timeout=86400)
        except (RedisError, OSError):
            pass
    content, mime, etag = value
    result = (
        HttpResponseNotModified()
        if etag in parse_etags(request.headers.get("If-None-Match", ""))
        else HttpResponse(content, content_type=mime)
    )
    result["ETag"] = etag
    result["Cache-Control"] = "public, max-age=86400, immutable"
    result["X-Content-Type-Options"] = "nosniff"
    return result

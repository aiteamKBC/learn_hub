"""Read-only Bunny qualification of authoritative LMS references, never a content mirror."""

import hashlib
import os
import re
from uuid import UUID

import httpx
from django.db import transaction
from django.utils import timezone

from core.errors import ServiceError

LIBRARIES = (("798153", "BUNNY_STREAM_API_KEY"), ("796471", "BUNNY_LIVE_STREAM_API_KEY"))
MARKER = re.compile(r"\[Module:([a-f0-9]{16})\]$")


def marker(module_id):
    return hashlib.sha256(module_id.encode()).hexdigest()[:16]


def eligible(row):
    proof = row.mapping_info.get("bunny_verification") or {}
    return proof.get("eligible") is True and bool(proof.get("collections"))


def read_collections(*, client=None):
    """Only GET, fixed provider/known libraries, bounded complete pagination."""
    owned = client is None
    client = client or httpx.Client(timeout=httpx.Timeout(25, connect=5), trust_env=False)
    result = []
    try:
        for library, fallback in LIBRARIES:
            key = os.getenv(f"BUNNY_LIBRARY_{library}_API_KEY") or os.getenv(fallback)
            if not key:
                raise ServiceError(
                    "bunny_not_configured", "Bunny library reading is not configured.", status=503
                )
            seen = set()
            for page in range(1, 101):
                response = client.get(
                    f"https://video.bunnycdn.com/library/{library}/collections",
                    headers={"AccessKey": key, "accept": "application/json"},
                    params={"page": page, "itemsPerPage": 100},
                )
                if response.status_code != 200:
                    raise ServiceError(
                        "bunny_unavailable",
                        "Bunny collection verification is temporarily unavailable.",
                        status=503,
                    )
                data = response.json()
                items, total = data["items"], int(data["totalItems"])
                if not isinstance(items, list) or not 0 <= total <= 10000 or len(items) > 100:
                    raise ValueError()
                for item in items:
                    identity = str(UUID(item["guid"]))
                    if identity in seen or int(item.get("videoLibraryId", library)) != int(library):
                        raise ValueError()
                    seen.add(identity)
                    count = int(item.get("videoCount") or 0)
                    if not 0 <= count <= 1000000:
                        raise ValueError()
                    result.append(
                        {
                            "library_id": library,
                            "collection_id": identity,
                            "name": str(item["name"])[:500],
                            "video_count": count,
                        }
                    )
                if len(seen) >= total:
                    if len(seen) != total:
                        raise ValueError()
                    break
                if not items:
                    raise ValueError()
            else:
                raise ValueError()
    except (httpx.HTTPError, ValueError, TypeError, KeyError):
        raise ServiceError(
            "bunny_snapshot_incomplete",
            "A complete Bunny collection inventory could not be verified.",
            status=503,
        ) from None
    finally:
        if owned:
            client.close()
    return result


def refresh(*, source_id, client=None):
    from .lms_models import LmsCourse

    snapshot = read_collections(client=client)
    by_marker = {}
    for item in snapshot:
        match = MARKER.search(item["name"])
        if match and item["video_count"] > 0:
            by_marker.setdefault(match[1], []).append({k: v for k, v in item.items() if k != "name"})
    checked_at = timezone.now().isoformat()
    qualified = 0
    # Provider failure never clears a previous verified set. Complete snapshots
    # replace only this local proof, keeping drafts, overrides and paid rights.
    with transaction.atomic():
        for row in LmsCourse.objects.select_for_update().filter(connection__source_id=source_id):
            collections = by_marker.get(marker(row.external_id), []) if row.source_present else []
            proof = {
                "eligible": bool(collections),
                "collections": collections,
                "checked_at": checked_at,
                "method": "source_module_marker",
            }
            row.mapping_info = {**row.mapping_info, "bunny_verification": proof}
            row.save(update_fields=["mapping_info"])
            qualified += bool(collections)
    return {
        "bunny_collections": len(snapshot),
        "bunny_qualified_courses": qualified,
        "bunny_checked_at": checked_at,
    }


def require_eligible(row):
    if not eligible(row):
        raise ServiceError(
            "bunny_course_required",
            "Verify this course's Bunny video collection before publishing.",
            status=409,
        )


def playback(uri):
    """Only a Source-validated component URI may call this scoped GET signer."""
    import time
    from datetime import UTC, datetime
    from urllib.parse import urlencode

    from core.lms_content import bunny_reference

    reference = bunny_reference(uri)
    if not reference:
        return None
    library, video = reference
    prefix = "BUNNY_STREAM_" if library == "798153" else "BUNNY_LIVE_STREAM_"
    api = os.getenv(f"BUNNY_LIBRARY_{library}_API_KEY") or os.getenv(prefix + "API_KEY")
    token_key = os.getenv(f"BUNNY_LIBRARY_{library}_TOKEN_KEY") or os.getenv(prefix + "TOKEN_KEY")
    if not api or not token_key:
        raise ServiceError("bunny_not_configured", "Bunny playback is not configured.", status=503)
    try:
        with httpx.Client(timeout=httpx.Timeout(20, connect=5), trust_env=False) as client:
            response = client.get(
                f"https://video.bunnycdn.com/library/{library}/videos/{video}", headers={"AccessKey": api}
            )
            if response.status_code != 200:
                raise ServiceError("video_unavailable", "This source video is unavailable.", status=404)
            data = response.json()
        if str(data.get("guid")) != video or int(data.get("videoLibraryId", library)) != int(library):
            raise ValueError()
        if int(data.get("status", 0)) != 4:
            raise ServiceError("video_processing", "This video is still processing.", status=409)
    except (httpx.HTTPError, ValueError, TypeError):
        raise ServiceError(
            "video_unavailable", "The source video could not be verified.", status=503
        ) from None
    expires = int(time.time()) + 300
    token = hashlib.sha256(f"{token_key}{video}{expires}".encode()).hexdigest()
    return {
        "url": f"https://iframe.mediadelivery.net/embed/{library}/{video}?"
        + urlencode({"token": token, "expires": expires, "autoplay": "false"}),
        "kind": "bunny_embed",
        "expires_at": datetime.fromtimestamp(expires, UTC).isoformat(),
    }

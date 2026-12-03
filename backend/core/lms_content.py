"""Source policy parsing shared by readiness and actual playback enforcement."""

import math
import re
from urllib.parse import parse_qs, urlsplit
from uuid import UUID


def bunny_reference(uri):
    """Known Source libraries only; this is an identity, never a public grant."""
    try:
        parts = urlsplit(uri)
        match = re.fullmatch(r"/embed/(798153|796471)/([a-fA-F0-9-]{36})", parts.path)
        if (
            parts.scheme != "https"
            or parts.hostname not in {"iframe.mediadelivery.net", "player.mediadelivery.net"}
            or parts.username
            or parts.password
            or parts.port not in {None, 443}
            or not match
        ):
            return None
        return match[1], str(UUID(match[2]))
    except (TypeError, ValueError):
        return None


def media_supported(uri, kind=None):
    try:
        parts = urlsplit(uri)
    except (TypeError, ValueError):
        return False
    if parts.scheme not in {"", "https"} or parts.username or parts.password:
        return False
    host = parts.hostname or ""
    if (
        not host
        and not parts.scheme
        and not parts.query
        and not parts.fragment
        and re.fullmatch(r"/learnhub-materials/[a-f0-9-]{36}/[a-f0-9]{32}/[a-zA-Z0-9._-]+", parts.path)
    ):
        return True
    if kind == "image" and public_quiz_image(uri):
        return True
    if kind == "external_link" and parts.scheme == "https":
        return not incomplete_media_reference(uri)
    if kind in {None, "video", "bunny_embed"} and bunny_reference(uri):
        return True
    embeds = {
        "drive_embed": "drive.google.com",
        "spotify_embed": "open.spotify.com",
        "soundcloud_embed": "w.soundcloud.com",
    }
    if kind in embeds:
        return parts.scheme == "https" and host == embeds[kind]
    if kind == "vimeo_embed":
        return parts.scheme == "https" and host in {"vimeo.com", "player.vimeo.com"}
    if parts.path.startswith("/curriculum_api/curriculum/uploads/"):
        return host in {"", "lms.kentbusinesscollege.org", "lms.kentbusinesscollege.net"}
    return (
        host in {"youtube.com", "www.youtube.com", "youtu.be"}
        or host.endswith(".blob.core.windows.net")
        or (
            host in {"kentbusinesscollege.org", "www.kentbusinesscollege.org"}
            and parts.path.startswith("/wp-content/uploads/")
        )
    )


def incomplete_media_reference(uri):
    """Known provider players need stable file identities, not just a viewer path."""
    try:
        parts = urlsplit(uri)
        query = parse_qs(parts.query)
    except (TypeError, ValueError):
        return False
    if parts.hostname == "view.officeapps.live.com":
        return not query.get("src", [""])[0]
    if parts.hostname in {"kentbusinesscollege.org", "www.kentbusinesscollege.org"} and re.fullmatch(
        r"/wp-json/kbc-lms/v1/material/\d+/(embed|view)", parts.path
    ):
        return not query.get("attachment_id", [""])[0].isdigit()
    return False


def legacy_file_reference(uri):
    try:
        parts = urlsplit(uri)
        identities = parse_qs(parts.query).get("attachment_id", [])
        return (
            parts.scheme == "https"
            and parts.hostname in {"kentbusinesscollege.org", "www.kentbusinesscollege.org"}
            and not parts.username
            and not parts.password
            and parts.port in {None, 443}
            and bool(re.fullmatch(r"/wp-json/kbc-lms/v1/material/[0-9]{1,20}/(?:view|embed)", parts.path))
            and len(identities) == 1
            and bool(re.fullmatch(r"[0-9]{1,20}", identities[0]))
        )
    except (TypeError, ValueError):
        return False


def public_quiz_image(uri):
    """Quiz images have no private grant endpoint; accept known public files only."""
    try:
        parts = urlsplit(uri)
    except (TypeError, ValueError):
        return False
    if parts.scheme != "https" or parts.username or parts.password:
        return False
    return (
        parts.hostname in {"kentbusinesscollege.org", "www.kentbusinesscollege.org"}
        and parts.path.startswith("/wp-content/uploads/")
    ) or (
        parts.hostname in {"lms.kentbusinesscollege.org", "lms.kentbusinesscollege.net"}
        and parts.path.startswith("/static/")
    )


def quiz_images_supported(questions):
    return all(
        public_quiz_image(uri)
        for question in questions
        for uri in [question.get("imageUrl"), *[a.get("imageUrl") for a in question["answers"]]]
        if uri
    )


def playback_policy(values):
    try:
        duration = float(values.get("durationSeconds") or float(values.get("durationMinutes") or 0) * 60)
        required = float(values.get("requiredProgressPercentage") or 0)
    except (TypeError, ValueError):
        return None
    # The LMS authoring contract defaults this setting to zero: no watch gate.
    # Do not invent a duration or mandatory percentage for those activities.
    if math.isfinite(required) and required == 0:
        return 0, 0
    if (
        not math.isfinite(duration)
        or not math.isfinite(required)
        or not 0 < duration <= 7 * 24 * 3600
        or not 0 < required <= 100
    ):
        return None
    return duration, required

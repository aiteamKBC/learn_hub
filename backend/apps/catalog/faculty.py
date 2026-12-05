"""KBC faculty and coaches: the in-house teaching staff shown on the public site.

``social_links["sections"]`` lists the public pages a person appears on: "faculty"
(/instructors) and/or "coaches" (/co-instructors). One person can be on both.

Faculty are ordinary approved ``InstructorProfile`` rows with ``instructor_type=in_house``,
so a course can later be linked to its teacher through ``CourseInstructor`` like any
other instructor. They have no password and never get a login email.

Photos are copied once into our private Azure container at ``public/instructors/<slug>.jpg``.
``User.avatar_url`` holds the stable app route below, which redirects to a short-lived
signed link, so every screen that already shows ``avatar_url`` works unchanged.
"""

import json
from pathlib import Path

from django.db import transaction
from django.db.models import IntegerField, Q, Value
from django.db.models.fields.json import KeyTextTransform
from django.db.models.functions import Cast, Coalesce
from django.http import HttpResponseRedirect
from django.utils import timezone

from apps.identity.models import InstructorProfile, User
from core.errors import ServiceError

DATA = Path(__file__).parent / "data" / "kbc_faculty.json"
COACH_DATA = Path(__file__).parent / "data" / "kbc_coaches.json"
COACH_PHOTOS = Path(__file__).parent / "data" / "coaches"
PHOTO_ROUTE = "/api/v1/catalog/instructors/{slug}/photo"
COACH_PHOTO_ROUTE = "/api/v1/catalog/coaches/{slug}/photo"
COACH_ROLE = "Skills coach"
EMAIL_DOMAIN = "faculty.kentbusinesscollege.invalid"  # placeholder: no inbox, never emailed
LIMIT = 60  # the faculty list is small; a hard cap keeps it one cheap query


def photo_key(slug: str) -> str:
    return f"public/instructors/{slug}.jpg"


def coach_photo_key(slug: str) -> str:
    return f"public/coaches/{slug}.webp"


def placement_query(placement):
    key = "show_on_home" if placement == "home" else "show_in_directory"
    return Q(**{f"social_links__{key}": True}) | (
        Q(instructor_type="in_house", social_links__sections__contains=["faculty"])
        & ~Q(social_links__has_key=key)
    )


def _approved():
    return InstructorProfile.objects.select_related("user").filter(
        status="approved", user__is_active=True, user__anonymized_at__isnull=True, public_slug__isnull=False
    )


def _shown(section: str):
    if section == "faculty":
        return _approved().filter(placement_query("directory"))
    return _approved().filter(instructor_type="in_house", social_links__sections__contains=[section])


def publicly_accessible(profile):
    from .api import _public
    from .instructor_profiles import placements
    from .models import CourseInstructor

    return (
        any(placements(profile)[key] for key in ["show_on_home", "show_in_directory"])
        or (
            profile.instructor_type == "in_house"
            and "coaches" in (profile.social_links or {}).get("sections", [])
        )
        or CourseInstructor.objects.filter(
            user=profile.user, is_visible=True, course_id__in=_public().values("id")
        ).exists()
    )


def public_profile(slug):
    from django.shortcuts import get_object_or_404

    p = get_object_or_404(_approved(), public_slug=slug)
    if not publicly_accessible(p):
        raise ServiceError("not_found", "This instructor profile is unavailable.", status=404)
    return p


# ---------------------------------------------------------------- reads


def public_faculty(*, home=False):
    """Approved instructors in the staff-selected placement and display order."""
    return list(
        _approved()
        .filter(placement_query("home" if home else "directory"))
        .annotate(
            display_order=Coalesce(
                Cast(KeyTextTransform("home_order", "social_links"), IntegerField()), Value(0)
            )
        )
        .order_by("display_order", "created_at", "id")[:LIMIT]
    )


def public_coaches():
    """Coaches, in the order of the coaching team list."""
    rows = list(_shown("coaches")[:LIMIT])
    return sorted(rows, key=lambda p: ((p.social_links or {}).get("coach_order", 999), p.user.full_name))


def as_coach(p: InstructorProfile) -> dict:
    return {
        "id": p.user_id,
        "slug": p.public_slug,
        "name": p.user.full_name,
        "role": COACH_ROLE,
        "photo_url": p.user.avatar_url,
    }


def _public_link(value):
    from .instructor_profiles import clean_url

    if not isinstance(value, str):
        return ""
    try:
        return clean_url(value)
    except ServiceError:
        return ""


def as_card(p: InstructorProfile) -> dict:
    links = p.social_links or {}
    return {
        "id": p.user_id,
        "slug": p.public_slug,
        "name": p.user.full_name,
        "headline": p.headline,
        "bio": p.bio,
        "photo_url": p.user.avatar_url,
        "linkedin_url": _public_link(links.get("linkedin", "")),
        "website_url": _public_link(p.website_url),
        "expertise": list(p.expertise or []),
    }


def photo_redirect(slug: str, *, preview=False):
    rows = (
        InstructorProfile.objects.select_related("user").filter(user__anonymized_at__isnull=True)
        if preview
        else _approved()
    )
    p = rows.filter(public_slug=slug, user__avatar_url=PHOTO_ROUTE.format(slug=slug)).first()
    public = bool(p and p.status == "approved" and p.user.is_active and publicly_accessible(p))
    response = _signed_redirect(bool(public or (preview and p)), photo_key(slug))
    if not public:
        response["Cache-Control"] = "private, no-store"
        response["Vary"] = "Cookie"
    return response


def coach_photo_redirect(slug: str):
    shown = _shown("coaches").filter(public_slug=slug, social_links__coach_photo=True).exists()
    return _signed_redirect(shown, coach_photo_key(slug))


def _signed_redirect(shown: bool, key: str):
    from core import storage

    if not shown or not storage.configured():
        raise ServiceError("not_found", "This photo is unavailable.", status=404)
    response = HttpResponseRedirect(storage.download_url(key))
    # The signed link lasts an hour; let browsers reuse the redirect for a while.
    response["Cache-Control"] = "public, max-age=600"
    return response


# ---------------------------------------------------------------- import


def load() -> list[dict]:
    return json.loads(DATA.read_text(encoding="utf-8"))


def copy_photo(slug: str, source_url: str) -> bool:
    """Download a photo once and upload it to Azure. Returns False if it failed."""
    import httpx

    from core import storage

    try:
        with httpx.Client(timeout=30, follow_redirects=True) as http:
            got = http.get(source_url)
            got.raise_for_status()
            kind = got.headers.get("content-type", "").split(";")[0]
            if not kind.startswith("image/"):
                return False
            put = http.put(
                storage.upload_url(photo_key(slug)),
                content=got.content,
                headers={"x-ms-blob-type": "BlockBlob", "Content-Type": kind},
            )
            put.raise_for_status()
    except httpx.HTTPError:
        return False
    return True


@transaction.atomic
def upsert(entry: dict, *, has_photo: bool) -> tuple[InstructorProfile, bool]:
    """Create or enrich a faculty member without replacing local profile decisions."""
    slug = entry["slug"]
    email = f"{slug}@{EMAIL_DOMAIN}"
    user = User.objects.filter(email=email).first()
    created = user is None
    if created:
        user = User(email=email, full_name=entry["name"])
        user.set_unusable_password()
    if not user.full_name:
        user.full_name = entry["name"]
    if has_photo and not user.avatar_url:
        user.avatar_url = PHOTO_ROUTE.format(slug=slug)
    user.save()

    profile = InstructorProfile.objects.filter(user=user).first()
    if InstructorProfile.objects.filter(public_slug=slug).exclude(user=user).exists():
        raise ServiceError("slug_taken", f"Another instructor already uses the slug {slug}.")
    if profile is None:
        profile = InstructorProfile(
            user=user,
            instructor_type=InstructorProfile.Type.IN_HOUSE,
            status=InstructorProfile.Status.APPROVED,
            approved_at=timezone.now(),
        )
    if profile.public_slug and profile.public_slug != slug:
        raise ServiceError("slug_changed", "This instructor already has a different public identity.")
    profile.public_slug = slug
    profile.headline = profile.headline or entry["headline"][:160]
    profile.bio = profile.bio or entry["bio"]
    profile.expertise = profile.expertise or entry.get("expertise", [])
    profile.social_links = _with_section(
        {"linkedin": entry["linkedin"], **(profile.social_links or {})}, "faculty"
    )
    profile.save()
    return profile, created


def _with_section(links: dict, section: str) -> dict:
    sections = list(links.get("sections") or [])
    if section not in sections:
        sections.append(section)
    return {**links, "sections": sections}


def load_coaches() -> list[dict]:
    return json.loads(COACH_DATA.read_text(encoding="utf-8"))


def upload_coach_photo(slug: str) -> bool:
    """Upload the coach's photo from the data folder to Azure. False if missing or failed."""
    import httpx

    from core import storage

    path = COACH_PHOTOS / f"{slug}.webp"
    if not path.exists():
        return False
    try:
        with httpx.Client(timeout=30) as http:
            put = http.put(
                storage.upload_url(coach_photo_key(slug)),
                content=path.read_bytes(),
                headers={"x-ms-blob-type": "BlockBlob", "Content-Type": "image/webp"},
            )
            put.raise_for_status()
    except httpx.HTTPError:
        return False
    return True


@transaction.atomic
def upsert_coach(entry: dict, *, order: int, has_photo: bool) -> tuple[InstructorProfile, bool]:
    """Add a coach, or mark an existing faculty member as a coach too. Only adds data:
    an existing person's name, role line and bio are left as they are."""
    slug = entry["slug"]
    email = f"{slug}@{EMAIL_DOMAIN}"
    user = User.objects.filter(email=email).first()
    created = user is None
    if created:
        user = User(email=email, full_name=entry["name"])
        user.set_unusable_password()
        user.save()
    if has_photo and not user.avatar_url:
        user.avatar_url = COACH_PHOTO_ROUTE.format(slug=slug)
        user.save(update_fields=["avatar_url"])

    profile = InstructorProfile.objects.filter(user=user).first()
    if profile is None:
        if InstructorProfile.objects.filter(public_slug=slug).exists():
            raise ServiceError("slug_taken", f"Another instructor already uses the slug {slug}.")
        profile = InstructorProfile(
            user=user,
            instructor_type=InstructorProfile.Type.IN_HOUSE,
            status=InstructorProfile.Status.APPROVED,
            approved_at=timezone.now(),
            public_slug=slug,
            headline=COACH_ROLE,
        )
    links = _with_section(profile.social_links or {}, "coaches")
    links["coach_order"] = order
    if has_photo:
        links["coach_photo"] = True
    profile.social_links = links
    profile.save()
    return profile, created

"""Staff-managed teacher profiles. Public placement and course assignment are independent."""

import hashlib
from uuid import uuid4

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator, validate_email
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify

from apps.identity.models import InstructorProfile, User
from core import html
from core.errors import ServiceError


def placements(profile):
    links = profile.social_links or {}
    legacy = profile.instructor_type == "in_house" and "faculty" in links.get("sections", [])
    return {
        "show_on_home": links.get("show_on_home", legacy),
        "show_in_directory": links.get("show_in_directory", legacy),
        "home_order": links.get("home_order", 0),
    }


def missing(profile):
    return [
        label
        for label, value in [
            ("Name", profile.user.full_name),
            ("Headline", profile.headline),
            ("Biography", profile.bio),
            ("Photo", profile.user.avatar_url),
        ]
        if not value.strip()
    ]


def version(profile):
    return hashlib.sha256(
        f"{profile.updated_at.isoformat()}:{profile.user.updated_at.isoformat()}".encode()
    ).hexdigest()


def clean_url(value, *, image=False, previous=""):
    value = value.strip()
    if not value:
        return value
    if (
        image
        and value == previous
        and value.startswith(("/api/v1/catalog/instructors/", "/api/v1/catalog/coaches/"))
        and value.endswith("/photo")
    ):
        return value
    if image and value.startswith("/api/v1/catalog/images/"):
        from uuid import UUID

        from .models import CatalogueImage

        try:
            image_id = UUID(value.removeprefix("/api/v1/catalog/images/"))
            if CatalogueImage.objects.filter(pk=image_id).exists():
                return value
        except ValueError:
            pass
    try:
        URLValidator(schemes=["https"])(value)
    except ValidationError as exc:
        raise ServiceError("bad_url", "Use a valid HTTPS address or upload a photo.") from exc
    return value


@transaction.atomic
def save(*, values, user_id=None):
    from .faculty import EMAIL_DOMAIN

    if user_id:
        profile = InstructorProfile.objects.select_for_update().select_related("user").get(user_id=user_id)
        if version(profile) != values["expected_version"]:
            raise ServiceError(
                "profile_changed",
                "This instructor was changed by another admin. Reload before saving.",
                status=409,
            )
        user = profile.user
    else:
        email = values.get("email", "").strip().lower() or f"teacher-{uuid4().hex}@{EMAIL_DOMAIN}"
        try:
            validate_email(email)
        except ValidationError as exc:
            raise ServiceError("bad_email", "Enter a valid email address.") from exc
        if User.objects.filter(email__iexact=email).exists():
            raise ServiceError(
                "email_exists",
                "This email already has an account. Use its existing instructor profile or invite the account to teach.",
            )
        user = User(email=email)
        user.set_unusable_password()
        profile = InstructorProfile(
            user=user, instructor_type="in_house", status="approved", approved_at=timezone.now()
        )
    user.full_name = html.plain(values["name"], 200).strip()
    if not user.full_name:
        raise ServiceError("name_required", "Enter the instructor's name.")
    user.avatar_url = clean_url(values["photo_url"], image=True, previous=user.avatar_url)
    profile.headline = html.plain(values["headline"], 160).strip()
    profile.bio = html.plain(values["bio"], 5000).strip()
    profile.website_url = clean_url(values["website_url"], previous=profile.website_url)
    profile.expertise = list(
        dict.fromkeys(html.plain(item, 80).strip() for item in values["expertise"] if item.strip())
    )
    links = dict(profile.social_links or {})
    links.update({key: values[key] for key in ["show_on_home", "show_in_directory", "home_order"]})
    links["linkedin"] = clean_url(values["linkedin_url"], previous=links.get("linkedin", ""))
    profile.social_links = links
    if (values["show_on_home"] or values["show_in_directory"]) and missing(profile):
        raise ServiceError(
            "profile_incomplete",
            "Add the name, headline, biography and photo before showing this profile publicly.",
        )
    if not profile.public_slug:
        stem = slugify(user.full_name)[:55] or "instructor"
        profile.public_slug = f"{stem}-{uuid4().hex[:10]}"
    user.save()
    profile.user = user
    profile.save()
    return profile

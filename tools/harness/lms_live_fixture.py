"""Real read-only LMS content, synthetic actors in the verified local database only."""

import json
import uuid

from allauth.account.models import EmailAddress
from django.conf import settings
from django.middleware.csrf import _get_new_csrf_string
from django.test import Client

from apps.catalog.lms_live import LIVE_MARKER, read_live
from apps.catalog.lms_models import LmsContentRevision, LmsCourse
from apps.catalog.lms_registry import sync_registry
from apps.identity.models import User
from core.tenancy import tenant_context


def main():
    assert all(
        settings.DATABASES[alias]["HOST"] == "127.0.0.1"
        and settings.DATABASES[alias]["NAME"] == "workspace_review"
        for alias in ("default", "owner")
    )
    assert settings.MAIL_MODE == "console"
    actors = {}
    suffix = uuid.uuid4().hex[:10]
    for label in ("staff", "learner", "other"):
        user = User.objects.create_user(
            email=f"lms-live-{label}-{suffix}@example.test",
            full_name=f"Local review {label}", is_staff=label == "staff",
        )
        EmailAddress.objects.create(user=user, email=user.email, verified=True, primary=True)
        client = Client()
        client.force_login(user, backend="django.contrib.auth.backends.ModelBackend")
        actors[label] = {"id": str(user.pk), "cookie": client.cookies[settings.SESSION_COOKIE_NAME].value}
    with tenant_context(staff=True):
        sync_registry(actor=User.objects.get(pk=actors["staff"]["id"]))
        row = LmsCourse.objects.select_related("connection", "latest_revision", "course").get(
            external_id="MOD-KBC-ALWI-CONSULTANCY"
        )
        assert row.latest_revision.fingerprint == LIVE_MARKER and row.course_id
        # Only reset this source listing in the disposable local database.
        row.is_public = False
        row.published_revision = None
        row.featured = False
        row.save()
        outline = read_live(row)["payload"]
        reading = next(item for item in outline["components"] if item["type"] == "reading")
        video = next(item for item in outline["components"] if item["type"] == "video")
        quiz_item = next(item for item in outline["components"] if item["type"] == "quiz")
        quiz_body = read_live(row, component_id=str(quiz_item["id"]))
        quiz = quiz_body["payload"]["quiz"]
        answers = [
            {"question_id": question["id"], "text": next(answer["text"] for answer in question["answers"] if answer["isCorrect"])}
            for question in quiz["questions"]
        ]
        descriptors = LmsContentRevision.objects.filter(fingerprint=LIVE_MARKER)
        assert all(set(payload) == {"storage", "module_id"} for payload in descriptors.values_list("payload", flat=True))
    print(json.dumps({
        "actors": actors, "csrf": _get_new_csrf_string(), "cookie_name": settings.SESSION_COOKIE_NAME,
        "source_id": str(row.pk), "source_title": row.title or row.source_title, "course_slug": row.course.slug,
        "course_id": str(row.course_id), "reading": reading["id"], "video": video["id"],
        "quiz": quiz_item["id"], "answers": answers, "records": LmsCourse.objects.filter(connection=row.connection).count(),
    }))

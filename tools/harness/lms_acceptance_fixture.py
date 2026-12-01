"""Synthetic browser fixtures. Refuse every database except isolated local Postgres."""

import json

from allauth.account.models import EmailAddress
from apps.catalog.lms_models import LmsConnection, LmsContentRevision, LmsCourse
from apps.catalog.models import Course, CourseVersion
from apps.catalog.tests.test_lms_mirror import bundle
from apps.identity.models import User
from apps.learning import lms_services
from apps.learning.models import Enrollment
from core.tenancy import tenant_context
from django.conf import settings
from django.middleware.csrf import _get_new_csrf_string
from django.test import Client
from django.utils import timezone


def main(real=False):
    assert all(
        settings.DATABASES[alias]["HOST"] == "127.0.0.1"
        and settings.DATABASES[alias]["NAME"] == "workspace_review"
        for alias in ("default", "owner")
    )
    actors = {}
    for label, is_staff in [("staff", True), ("learner", False), ("other", False)]:
        user, _ = User.objects.get_or_create(
            email=f"lms-acceptance-{label}@example.test",
            defaults={"full_name": f"Acceptance {label}", "is_staff": is_staff},
        )
        EmailAddress.objects.get_or_create(
            user=user, email=user.email, defaults={"verified": True, "primary": True}
        )
        client = Client()
        client.force_login(user, backend="django.contrib.auth.backends.ModelBackend")
        actors[label] = {
            "id": str(user.pk),
            "cookie": client.cookies[settings.SESSION_COOKIE_NAME].value,
        }
    if real:
        course = LmsCourse.objects.select_related("latest_revision").get(
            external_id="MOD-KBC-ALWI-CONSULTANCY"
        )
        assert course.latest_revision.supported
        course.published_revision = course.latest_revision
        course.delivery_kind = "recorded"
        course.save()
        with tenant_context(staff=True):
            access = lms_services.grant(
                user=User.objects.get(pk=actors["learner"]["id"]),
                source_course=course,
                grant_key="local-real-curriculum-acceptance",
            )
            access.progress.all().delete()
            access.attempts.all().delete()
        content = access.revision.payload
        reading = next(
            item for item in content["components"] if item["type"] == "reading"
        )
        video = next(item for item in content["components"] if item["type"] == "video")
        quiz_component = next(
            item for item in content["components"] if item["type"] == "quiz"
        )
        quiz = next(
            quiz
            for quiz in content["quizzes"]
            if str(quiz["id"]) == str(quiz_component["settings"]["linkedQuizId"])
        )
        assert all(
            question["type"] == "single_choice" for question in quiz["questions"]
        )
        answers = [
            {
                "question_id": question["id"],
                "text": next(
                    answer["text"]
                    for answer in question["answers"]
                    if answer["isCorrect"]
                ),
            }
            for question in quiz["questions"]
        ]
        print(
            json.dumps(
                {
                    "actors": actors,
                    "csrf": _get_new_csrf_string(),
                    "cookie_name": settings.SESSION_COOKIE_NAME,
                    "access_id": str(access.pk),
                    "reading": reading["id"],
                    "video": video["id"],
                    "quiz": quiz_component["id"],
                    "answers": answers,
                }
            )
        )
        return
    connection, _ = LmsConnection.objects.get_or_create(source_id="lms-acceptance")
    course, _ = LmsCourse.objects.get_or_create(
        connection=connection,
        external_id="m1",
        defaults={
            "source_title": "Acceptance learning material",
            "delivery_kind": "recorded",
        },
    )
    content = bundle(title="Acceptance learning material")
    revision, _ = LmsContentRevision.objects.get_or_create(
        source_course=course,
        fingerprint=content["fingerprint"],
        defaults={
            "payload": content["payload"],
            "source_as_of": content["source_as_of"],
            "component_count": 2,
            "week_count": 1,
            "supported": True,
        },
    )
    course.latest_revision = revision
    course.published_revision = revision
    course.save()
    course.title = ""
    course.save(update_fields=["title"])
    with tenant_context(staff=True):
        access = lms_services.grant(
            user=User.objects.get(pk=actors["learner"]["id"]),
            source_course=course,
            grant_key="local-browser-acceptance",
        )
        # Reset only this synthetic local fixture between acceptance runs.
        access.attempts.all().delete()
        access.progress.all().delete()
        catalogue, _ = Course.objects.get_or_create(
            slug="lms-acceptance-route",
            defaults={
                "title": "Acceptance course route",
                "ownership": "platform",
                "status": "published",
                "created_by_id": actors["staff"]["id"],
            },
        )
        version, _ = CourseVersion.objects.get_or_create(
            course=catalogue, number=1, defaults={"status": "published"}
        )
        catalogue.live_version = version
        catalogue.save(update_fields=["live_version"])
        enrollment, _ = Enrollment.objects.get_or_create(
            user_id=actors["learner"]["id"],
            course=catalogue,
            defaults={"source": "free", "enrolled_at": timezone.now()},
        )
        course.course = catalogue
        course.save(update_fields=["course"])
        access.enrollment = enrollment
        access.save(update_fields=["enrollment"])
    print(
        json.dumps(
            {
                "actors": actors,
                "csrf": _get_new_csrf_string(),
                "cookie_name": settings.SESSION_COOKIE_NAME,
                "access_id": str(access.pk),
                "source_id": str(course.pk),
                "component_id": "c1",
                "quiz_component": "c2",
                "course_slug": catalogue.slug,
            }
        )
    )


if __name__ == "__main__":
    main()

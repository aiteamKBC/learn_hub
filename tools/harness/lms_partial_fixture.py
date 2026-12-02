"""Real Source references; synthetic actors/wallet/settlement only in local Postgres."""

import json
import uuid

from allauth.account.models import EmailAddress
from django.conf import settings
from django.middleware.csrf import _get_new_csrf_string
from django.test import Client
from django.utils import timezone

from apps.catalog.lms_live import LIVE_MARKER, read_live
from apps.catalog.lms_models import LmsCourse
from apps.catalog.lms_publishing import publish_listing
from apps.catalog.lms_readiness import review
from apps.catalog.lms_registry import sync_registry
from apps.commerce import instalments, wallet
from apps.commerce.models import CoursePrice, PriceTier
from apps.identity.models import User
from core.tenancy import tenant_context


def isolated():
    assert all(settings.DATABASES[alias]["HOST"] == "127.0.0.1" and settings.DATABASES[alias]["NAME"] == "workspace_review" for alias in ("default", "owner"))
    assert settings.MAIL_MODE == "console"


def main():
    isolated()
    tag = uuid.uuid4().hex[:10]
    actors = {}
    for role in ("staff", "learner", "other", "staged"):
        user = User.objects.create_user(f"partial-{role}-{tag}@example.test", full_name=f"Local partial {role} {tag}", is_staff=role == "staff")
        EmailAddress.objects.create(user=user, email=user.email, verified=True, primary=True)
        client = Client()
        client.force_login(user, backend="django.contrib.auth.backends.ModelBackend")
        actors[role] = {"id": str(user.pk), "name": user.full_name, "cookie": client.cookies[settings.SESSION_COOKIE_NAME].value}
    with tenant_context(staff=True):
        staff = User.objects.get(pk=actors["staff"]["id"])
        sync_registry(actor=staff)
        row = LmsCourse.objects.select_related("connection", "latest_revision", "course").get(external_id="MOD-KBC-ALWI-CONSULTANCY")
        assert row.latest_revision.fingerprint == LIVE_MARKER and row.course_id
        row.delivery_kind = "recorded"
        row.published_revision = row.latest_revision
        row.save()
        errors, scope = review(row, row.latest_revision, refresh=True)
        assert not errors, "The actual Source course is not ready for this acceptance run"
        if scope:
            row.mapping_info = {**row.mapping_info, "delivery_scope": scope}
        tier = PriceTier.objects.create(name="Local scope " + tag, gbp_minor=2000)
        CoursePrice.objects.update_or_create(course=row.course, defaults={"is_free": False, "tier": tier})
        row.course.full_course_token_price = 30
        row.course.access_days = None
        row.course.save()
        publish_listing(row, actor=staff)
        row.is_public = True
        row.save()
        outline = read_live(row)["payload"]
        reading = next(item for item in outline["components"] if item["type"] == "reading")
        quiz = next(item for item in outline["components"] if item["type"] == "quiz")
        video = next(item for item in outline["components"] if item["type"] == "video")
        wallet.grant_tokens(user=User.objects.get(pk=actors["learner"]["id"]), source="admin", amount=100, actor=staff, note="Synthetic isolated browser acceptance only")
        instalments.configure_plan(course=row.course, currency="GBP", total_minor=2000, count=2, schedule_start=timezone.localdate(), early_release="immediate", retry_count=0, retry_interval_days=1, enabled=True, stages=[
            {"title": "Source reading stage", "lecture_keys": [reading["id"]], "instalment_numbers": [1], "release_month": 1},
            {"title": "Remaining Source activities", "lecture_keys": [item["id"] for item in outline["components"] if item["id"] != reading["id"]], "instalment_numbers": [2], "release_month": 2},
        ])
    print(json.dumps({"actors": actors, "cookie_name": settings.SESSION_COOKIE_NAME, "csrf": _get_new_csrf_string(),
        "source_id": str(row.pk), "source_external_id": row.external_id, "source_title": row.title or row.source_title,
        "course_id": str(row.course_id), "course_slug": row.course.slug,
        "reading": reading["id"], "reading_title": reading["title"], "quiz": quiz["id"], "quiz_title": quiz["title"], "video": video["id"], "component_count": len(outline["components"])}))


def settle(purchase_id, number):
    """Synthetic provider callback proof; never claim actual funds were collected."""
    isolated()
    from apps.commerce.models import CourseInstalmentPurchase

    with tenant_context(staff=True):
        purchase = CourseInstalmentPurchase.objects.select_related("user", "plan").get(pk=purchase_id)
        assert purchase.user.email.startswith("partial-staged-") and purchase.user.email.endswith("@example.test")
        assert purchase.plan.lms_scope and purchase.total_minor == 2000 and purchase.currency_id == "GBP"
        payment = purchase.instalments.get(number=number)
        instalments.instalment_paid(instalment_id=payment.pk, payment_reference="isolated-source-stage-" + str(payment.pk), amount_minor=payment.amount_minor, currency="GBP")
    print(json.dumps({"result": "PASS", "synthetic_local_settlement": True, "number": number, "actual_funds_collected": False}))

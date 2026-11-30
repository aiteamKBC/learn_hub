"""Prepare only the fixed demo identities used by the private workspace picker."""

import hashlib
import json

from allauth.account.models import EmailAddress
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.identity.models import InstructorProfile, User
from apps.org.models import MemberUnit, Organization, OrgMember, OrgRoleAssignment, OrgUnit
from apps.org.services import create_organization, create_unit
from core.dev_switch import ACTORS, COMPANY_SLUG, _actors
from core.tenancy import tenant_context
from core.workspace_preview import enabled


def database_fingerprint():
    config = settings.DATABASES["default"]
    target = f"{config.get('HOST', '').replace('-pooler', '')}:{config.get('PORT', '')}/{config['NAME']}"
    return hashlib.sha256(target.encode()).hexdigest()


class Command(BaseCommand):
    help = "Dry-run workspace accounts; --apply requires the verified database fingerprint."

    def add_arguments(self, parser):
        parser.add_argument("--apply", action="store_true")
        parser.add_argument("--expected-database", default="")

    def handle(self, *args, **options):
        if not enabled() or settings.MAIL_MODE != "console":
            raise CommandError("Enable private workspace preview with console mail first.")
        if settings.STRIPE_SECRET_KEY and not settings.STRIPE_SECRET_KEY.startswith("sk_test_"):
            raise CommandError("Workspace accounts require test payments.")
        fingerprint = database_fingerprint()
        if not options["apply"]:
            self.stdout.write(
                json.dumps(
                    {
                        "database_fingerprint": fingerprint,
                        "apply": False,
                        "workspaces": [info for _, info in _actors()],
                    },
                    default=str,
                )
            )
            return
        if options["expected_database"] != fingerprint:
            raise CommandError("Apply requires --expected-database from the verified dry run.")
        created = 0
        with transaction.atomic(), tenant_context(staff=True):
            users = {}
            for key, spec in ACTORS.items():
                user = User.objects.filter(email=spec.email).first()
                if user is None:
                    user = User.objects.create_user(
                        spec.email, full_name=f"Workspace {spec.label}", is_staff=spec.kind == "staff"
                    )
                    created += 1
                    if spec.kind == "instructor":
                        InstructorProfile.objects.create(
                            user=user,
                            status="approved",
                            public_slug=f"workspace-instructor-{str(user.id)[:8]}",
                        )
                    EmailAddress.objects.create(user=user, email=user.email, verified=True, primary=True)
                if not user.is_active:
                    raise CommandError(f"{key} is inactive; no existing account was changed.")
                users[key] = user
            org = Organization.objects.filter(slug=COMPANY_SLUG).first()
            if org is None:
                org = create_organization(
                    name="LearnHub Workforce Demo", slug=COMPANY_SLUG, owner=users["employer"]
                )
            if org.status not in ("active", "trial"):
                raise CommandError("The demo company is inactive; no existing company was changed.")
            root = OrgUnit.objects.filter(org=org, parent__isnull=True, archived_at__isnull=True).first()
            if root is None:
                raise CommandError("The demo company needs an active root unit.")
            operations = OrgUnit.objects.filter(org=org, name="Operations", archived_at__isnull=True).first()
            if operations is None:
                operations = create_unit(parent=root, kind="department", name="Operations")
            for key, spec in ACTORS.items():
                if spec.kind not in ("company", "owner"):
                    continue
                member, _ = OrgMember.objects.get_or_create(
                    org=org,
                    user=users[key],
                    removed_at__isnull=True,
                    defaults={
                        "role": "owner" if spec.kind == "owner" else "learner",
                        "joined_at": timezone.now(),
                    },
                )
                if not MemberUnit.objects.filter(org=org, member=member, is_primary=True).exists():
                    MemberUnit.objects.create(org=org, member=member, unit=operations, is_primary=True)
                if spec.responsibility:
                    unit = operations if spec.responsibility in ("department_head", "line_manager") else None
                    OrgRoleAssignment.objects.get_or_create(
                        org=org,
                        member=member,
                        code=spec.responsibility,
                        unit=unit,
                        revoked_at__isnull=True,
                        defaults={"assigned_by": users["admin"]},
                    )
            available = [info for _, info in _actors()]
            missing = [info["key"] for info in available if not info["available"]]
            if missing:
                raise CommandError("Existing demo identities have unexpected roles: " + ", ".join(missing))
        self.stdout.write(
            json.dumps(
                {
                    "workspaces_ready": len(available),
                    "users_created": created,
                    "emails_sent": 0,
                    "payments_created": 0,
                }
            )
        )

"""Switch allowlisted demo identities, with private activation outside local development."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from django.contrib.auth import get_user_model, login, logout
from django.http import JsonResponse
from ninja import Router, Schema
from ninja.throttling import AnonRateThrottle
from pydantic import Field

from core.errors import ServiceError
from core.tenancy import tenant_context
from core.workspace_preview import (
    COOKIE,
    MAX_AGE,
    SESSION_ACTOR,
    activate,
    allowed,
    direct_entry_enabled,
    enabled,
    local_enabled,
    require_access,
    require_csrf,
)


class WorkspaceThrottle(AnonRateThrottle):
    scope = "workspace_preview"


class WorkspaceActivationThrottle(AnonRateThrottle):
    scope = "workspace_activation"


# Role navigation must not consume the anonymous catalogue/CSRF request budget.
router = Router(tags=["workspace-preview"], throttle=[WorkspaceThrottle("120/m")])


@dataclass(frozen=True)
class ActorSpec:
    label: str
    email: str
    home: str
    kind: str
    responsibility: str = ""


# Browsers cannot submit arbitrary identities, staff flags or role claims.
ACTORS = {
    "b2c_learner": ActorSpec("Learner B2C", "workspace.customer@learnhub.example", "/learn", "personal"),
    "b2b_learner": ActorSpec("Learner B2B", "workforce.learner@learnhub.example", "/learn", "company"),
    "employer": ActorSpec("Company admin", "workforce.owner@learnhub.example", "/business", "owner"),
    "instructor": ActorSpec("Instructor", "workspace.instructor@learnhub.example", "/studio", "instructor"),
    "admin": ActorSpec("Platform admin", "admin@learnhub.example.com", "/console", "staff"),
    "hr_admin": ActorSpec("HR", "workforce.hr@learnhub.example", "/business", "company", "hr_admin"),
    "executive": ActorSpec(
        "Executive", "workforce.executive@learnhub.example", "/business", "company", "executive"
    ),
    "department_head": ActorSpec(
        "Head of department", "workforce.hod@learnhub.example", "/business", "company", "department_head"
    ),
    "line_manager": ActorSpec(
        "Line manager", "workforce.manager@learnhub.example", "/business", "company", "line_manager"
    ),
}
COMPANY_SLUG = "learnhub-workforce-demo"


def actor_specs():
    """Use the original four demo accounts only in local development."""
    if local_enabled():
        return {
            "b2b_learner": ACTORS["b2b_learner"],
            "b2c_learner": ActorSpec(
                "Learner B2C", "priya.nair@learnhub.example.com", "/learn", "local_personal"
            ),
            "employer": ActorSpec("Employer", ACTORS["employer"].email, "/business", "owner"),
            "admin": ActorSpec("Admin", ACTORS["admin"].email, "/console", "staff"),
        }
    return ACTORS


class DevActorOut(Schema):
    key: str
    label: str
    org_name: str | None
    org_id: UUID | None
    home: str
    available: bool


class DevWorkspaceStatus(Schema):
    enabled: bool
    unlocked: bool
    actor: str | None
    direct_entry: bool = False


class DevWorkspaceActivate(Schema):
    secret: str = Field(min_length=1, max_length=512)


class DevSwitchIn(Schema):
    actor: str = Field(max_length=64)


def _actors():
    from apps.org.models import OrgMember, OrgRoleAssignment

    specs = actor_specs()
    with tenant_context(staff=True):
        users = {
            u.email: u
            for u in get_user_model()
            .objects.filter(
                email__in=[a.email for a in specs.values()],
                is_active=True,
            )
            .select_related("instructor_profile")
        }
        members = {
            m.user_id: m
            for m in OrgMember.objects.filter(
                user_id__in=[u.id for u in users.values()],
                org__slug=COMPANY_SLUG,
                removed_at__isnull=True,
                org__status__in=("active", "trial"),
            ).select_related("org")
        }
        responsibilities = set(
            OrgRoleAssignment.objects.filter(
                member_id__in=[m.id for m in members.values()],
                revoked_at__isnull=True,
            ).values_list("member_id", "code")
        )
        result = []
        for key, spec in specs.items():
            user = users.get(spec.email)
            member = members.get(user.id) if user else None
            profile = getattr(user, "instructor_profile", None)
            available = bool(user)
            if spec.kind == "staff":
                available = bool(user and user.is_staff)
            elif spec.kind == "instructor":
                available = bool(user and not user.is_staff and profile and profile.status == "approved")
            elif spec.kind == "personal":
                available = bool(user and not user.is_staff and not profile)
            elif spec.kind == "local_personal":
                # This existing demo identity also teaches; retain its real permissions.
                available = bool(user and not user.is_staff)
            elif spec.kind == "owner":
                available = bool(user and not user.is_staff and member and member.role in ("owner", "admin"))
            else:
                available = bool(
                    user
                    and not user.is_staff
                    and member
                    and member.role == "learner"
                    and (
                        {code for member_id, code in responsibilities if member_id == member.id}
                        == ({spec.responsibility} if spec.responsibility else set())
                    )
                )
            result.append(
                (
                    user,
                    {
                        "key": key,
                        "label": spec.label,
                        "home": spec.home,
                        "available": available,
                        "org_id": member.org_id if member and spec.kind in ("owner", "company") else None,
                        "org_name": member.org.name if member and spec.kind in ("owner", "company") else None,
                    },
                )
            )
        return result


@router.get("/status", response=DevWorkspaceStatus, auth=None, include_in_schema=False)
def status(request):
    unlocked = allowed(request)
    actor = request.session.get(SESSION_ACTOR) if unlocked else None
    return JsonResponse(
        {
            "enabled": enabled(),
            "unlocked": unlocked,
            "actor": actor,
            **({"direct_entry": True} if direct_entry_enabled() else {}),
        },
        headers={"Cache-Control": "private, no-store"},
    )


@router.post(
    "/activate",
    response=DevWorkspaceStatus,
    auth=None,
    include_in_schema=False,
    throttle=[WorkspaceActivationThrottle("5/m")],
)
def activate_workspace(request, body: DevWorkspaceActivate):
    require_csrf(request)
    return activate(request, body.secret, JsonResponse({"enabled": True, "unlocked": True, "actor": None}))


@router.get("/actors", response=list[DevActorOut], auth=None, include_in_schema=False)
def actors(request):
    require_access(request)
    return JsonResponse(
        [info for _, info in _actors()], safe=False, headers={"Cache-Control": "private, no-store"}
    )


@router.post("/switch", response=DevActorOut, auth=None, include_in_schema=False)
def switch(request, body: DevSwitchIn):
    require_access(request)
    require_csrf(request)
    if body.actor not in actor_specs():
        raise ServiceError("unknown_actor", "Choose one of the listed workspaces.", status=400)
    user, info = next(row for row in _actors() if row[1]["key"] == body.actor)
    if not info["available"]:
        raise ServiceError("actor_missing", "This workspace account or role is not set up yet.", status=409)
    logout(request)
    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    request.session[SESSION_ACTOR] = body.actor
    request.session.set_expiry(MAX_AGE)
    return JsonResponse(info, headers={"Cache-Control": "private, no-store"})


@router.post("/exit", response=DevWorkspaceStatus, auth=None, include_in_schema=False)
def exit_workspace(request):
    require_csrf(request)
    logout(request)
    response = JsonResponse({"enabled": enabled(), "unlocked": False, "actor": None})
    response.delete_cookie(COOKIE, path="/", samesite="Strict")
    response["Cache-Control"] = "private, no-store"
    return response

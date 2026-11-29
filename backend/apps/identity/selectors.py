"""Read-only identity selectors; roles and learning evidence remain independent."""
from django.db.models import Exists, OuterRef, Q

from .models import InstructorProfile, User


def learner_accounts():
    """Classify from canonical roles plus learning history, without losing multi-role users.

    Ordinary marketplace accounts need no enrolment yet. Administrative/teaching
    roles require positive learning evidence. Historical access remains discoverable.
    Scope is a classification, never an authorization to access course content.
    """
    from apps.commerce.models import Subscription
    from apps.learning.models import Enrollment
    from apps.org.models import OrgMember
    from apps.platform.models import ContentEntitlement

    mine = Enrollment.objects.filter(user_id=OuterRef("pk"))
    memberships = OrgMember.objects.filter(user_id=OuterRef("pk"), removed_at__isnull=True)
    return User.objects.annotate(
        has_membership=Exists(memberships),
        has_teaching_role=Exists(InstructorProfile.objects.filter(user_id=OuterRef("pk"))),
        personal_history=Exists(mine.filter(org__isnull=True)),
        personal_rights=Exists(ContentEntitlement.objects.filter(user_id=OuterRef("pk"))),
        personal_subscription=Exists(Subscription.objects.filter(user_id=OuterRef("pk"), org__isnull=True)),
        company_history=Exists(mine.filter(org__isnull=False)),
        company_learner=Exists(memberships.filter(role__in=[OrgMember.Role.LEARNER, OrgMember.Role.MANAGER])),
    ).annotate(
        personal_learner=Q(personal_history=True) | Q(personal_rights=True) | Q(personal_subscription=True)
        | Q(is_staff=False, is_superuser=False, has_teaching_role=False, has_membership=False),
        company_learning=Q(company_history=True) | Q(company_learner=True),
    ).filter(Q(personal_learner=True) | Q(company_learning=True))

from django.apps import AppConfig


class HcmConfig(AppConfig):
    name = "apps.hcm"
    label = "hcm"
    verbose_name = "HCM"

    def ready(self):
        from django.db.models.signals import post_save

        from apps.org.models import OrgMember

        post_save.connect(_member_profile, sender=OrgMember, dispatch_uid="hcm_member_profile")


def _member_profile(sender, instance, created, raw=False, **kwargs):
    """Every new company member gets an HR profile straight away (insert only)."""
    if not created or raw:
        return
    from core.tenancy import tenant_context

    from .models import MemberProfile

    with tenant_context(org_id=instance.org_id):
        MemberProfile.objects.get_or_create(org_id=instance.org_id, member_id=instance.id)

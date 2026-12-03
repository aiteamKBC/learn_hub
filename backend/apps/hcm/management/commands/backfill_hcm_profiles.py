"""Create the missing HR profile for every active company member.

Insert only and safe to run again:
    python manage.py backfill_hcm_profiles            # every company
    python manage.py backfill_hcm_profiles --org <id> # one company
"""

from django.core.management.base import BaseCommand

from apps.hcm import services
from apps.org.models import Organization
from core.tenancy import tenant_context


class Command(BaseCommand):
    help = "Create missing HCM member profiles (insert only)."

    def add_arguments(self, parser):
        parser.add_argument("--org", help="Only this organisation id.")

    def handle(self, *args, **opts):
        with tenant_context(staff=True):
            orgs = Organization.objects.all()
            if opts["org"]:
                orgs = orgs.filter(pk=opts["org"])
            org_ids = list(orgs.values_list("id", flat=True))
        total = 0
        for org_id in org_ids:
            with tenant_context(org_id=org_id, staff=True):
                total += services.ensure_profiles(org_id=org_id)
        self.stdout.write(f"Created {total} profile(s) across {len(org_ids)} organisation(s).")

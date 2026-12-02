"""Refresh authorised source references; curriculum remains in the LMS in v2."""

import json

from django.core.management.base import BaseCommand, CommandError

from apps.catalog.lms_source import SourceError
from apps.catalog.lms_sync import sync_source
from core.errors import ServiceError
from core.tenancy import tenant_context


class Command(BaseCommand):
    help = "Refresh source catalogue references; every new item stays unpublished."

    def add_arguments(self, parser):
        parser.add_argument("--module", action="append", default=[], dest="modules")
        parser.add_argument("--full", action="store_true")

    def handle(self, *args, **options):
        try:
            with tenant_context(staff=True):
                result = sync_source(content_module_ids=options["modules"], full=options["full"])
            self.stdout.write(json.dumps(result))
        except (SourceError, ServiceError) as exc:
            raise CommandError("LMS sync: " + exc.code) from None

"""Import an authorised source snapshot into Evidrise's own tables only."""

import json

from django.core.management.base import BaseCommand, CommandError

from apps.catalog.lms_source import SourceError
from apps.catalog.lms_sync import sync_source
from core.errors import ServiceError


class Command(BaseCommand):
    help = "Synchronise source metadata/content locally; every new item stays unpublished."

    def add_arguments(self, parser):
        parser.add_argument("--module", action="append", default=[], dest="modules")
        parser.add_argument("--full", action="store_true")

    def handle(self, *args, **options):
        try:
            self.stdout.write(
                json.dumps(sync_source(content_module_ids=options["modules"], full=options["full"]))
            )
        except (SourceError, ServiceError) as exc:
            raise CommandError("LMS sync: " + exc.code) from None

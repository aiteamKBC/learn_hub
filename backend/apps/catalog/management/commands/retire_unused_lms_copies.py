import json
import os

from django.core.management.base import BaseCommand, CommandError

from apps.catalog.lms_retirement import retire_unused_copies


class Command(BaseCommand):
    help = "Retire unreferenced pilot curriculum copies after conversion to live LMS references. Learner history is protected."

    def add_arguments(self, parser):
        parser.add_argument("--apply", action="store_true")

    def handle(self, *args, **options):
        source_id = os.getenv("LMS_SOURCE_ID", "")
        if not source_id:
            raise CommandError("The LMS source is not configured.")
        self.stdout.write(json.dumps(retire_unused_copies(source_id, apply=options["apply"])))

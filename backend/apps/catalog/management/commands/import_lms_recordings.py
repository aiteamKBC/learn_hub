"""Import marketing metadata as drafts, explicitly targeted at a verified database."""

import hashlib
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.catalog.recordings import import_editions, read_bundle
from apps.identity.models import User
from core.errors import ServiceError
from core.tenancy import tenant_context


def database_fingerprint() -> str:
    config = settings.DATABASES["default"]
    target = f"{config.get('HOST', '').replace('-pooler', '')}:{config.get('PORT', '')}/{config['NAME']}"
    return hashlib.sha256(target.encode()).hexdigest()


class Command(BaseCommand):
    help = "Validate a local recording review folder; --apply creates hidden drafts only."

    def add_arguments(self, parser):
        parser.add_argument("--review-dir", required=True, type=Path)
        parser.add_argument("--apply", action="store_true")
        parser.add_argument("--expected-database", default="")
        parser.add_argument("--actor-id", default="")

    def handle(self, *args, **options):
        try:
            entries = read_bundle(options["review_dir"])
        except (OSError, ValueError, KeyError, TypeError, ServiceError) as error:
            raise CommandError(
                "The review folder could not be validated. Check its files and image manifest."
            ) from error
        fingerprint = database_fingerprint()
        self.stdout.write(f"Validated {len(entries)} recording editions. Database fingerprint: {fingerprint}")
        if not options["apply"]:
            self.stdout.write(
                "DRY RUN: no database or source-system changes. All imported courses will be drafts."
            )
            return
        if options["expected_database"] != fingerprint or not options["actor_id"]:
            raise CommandError("Apply requires --expected-database from the dry run and a staff --actor-id.")
        by = User.objects.filter(pk=options["actor_id"], is_staff=True, is_active=True).first()
        if not by:
            raise CommandError("Choose an active staff account as the import actor.")
        with tenant_context(user_id=by.id, staff=True):
            result = import_editions(entries=entries, by=by)
        self.stdout.write(
            f"Imported {result['created']} drafts; kept {result['skipped']} existing editions. Published: 0."
        )

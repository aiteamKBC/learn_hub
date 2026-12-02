"""Explicitly targeted import of real public KBC catalogue metadata and generated covers."""

import hashlib
import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.catalog.kbc_import import DEFAULT_MANIFEST, import_catalogue, import_preview, read_manifest
from apps.identity.models import User
from core.errors import ServiceError
from core.tenancy import tenant_context


class Command(BaseCommand):
    help = "Review/import real KBC catalogue information; never publishes lessons or creates prices."

    def add_arguments(self, parser):
        parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
        parser.add_argument("--apply", action="store_true")
        parser.add_argument("--publish-information", action="store_true")
        parser.add_argument("--activate-kbc", action="store_true")
        parser.add_argument("--expected-database", default="")
        parser.add_argument("--actor-id", default="")

    def handle(self, *args, **options):
        try:
            bundle = read_manifest(options["manifest"])
        except (OSError, ValueError, TypeError, KeyError, ServiceError) as error:
            raise CommandError(f"Catalogue validation failed: {error}") from error
        config = settings.DATABASES["default"]
        target = f"{config.get('HOST', '').replace('-pooler', '')}:{config.get('PORT', '')}/{config['NAME']}"
        fingerprint = hashlib.sha256(target.encode()).hexdigest()
        with tenant_context(staff=True):
            preview = import_preview(bundle)
        self.stdout.write(json.dumps({"database_fingerprint": fingerprint, "preview": preview}))
        if not options["apply"]:
            self.stdout.write(
                "DRY RUN: no changes. Information-only catalogue; no lessons, prices or enrolments."
            )
            return
        if options["expected_database"] != fingerprint or not options["actor_id"]:
            raise CommandError("Apply requires the dry-run fingerprint and an existing staff actor UUID.")
        actor = User.objects.filter(pk=options["actor_id"], is_active=True, is_staff=True).first()
        if actor is None:
            raise CommandError("Choose an active platform staff actor.")
        if options["activate_kbc"] and not options["publish_information"]:
            raise CommandError("Activate KBC only with --publish-information after reviewing the catalogue.")
        with tenant_context(user_id=actor.id, staff=True):
            result = import_catalogue(
                bundle=bundle,
                by=actor,
                publish=options["publish_information"],
                activate=options["activate_kbc"],
            )
        self.stdout.write(json.dumps(result))

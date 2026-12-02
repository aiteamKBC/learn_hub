"""Check the service contract without importing or changing any records."""

import json

from django.core.management.base import BaseCommand, CommandError

from apps.catalog.lms_source import ApprenticeSource, SourceConfig, SourceError


class Command(BaseCommand):
    help = "Read-only Apprentice content inventory connection check; no import or publication."

    def add_arguments(self, parser):
        parser.add_argument("--inventory", action="store_true", help="Read a complete inventory snapshot.")
        parser.add_argument(
            "--configuration", action="store_true", help="Report local settings without a network request."
        )

    def handle(self, *args, **options):
        try:
            config = SourceConfig.from_env()
            if options["configuration"]:
                if options["inventory"]:
                    raise CommandError("Choose --configuration or --inventory.")
                self.stdout.write(
                    json.dumps(
                        {
                            "source_id": config.source_id,
                            "enabled": config.enabled,
                            "url_configured": bool(config.base_url),
                            "credential_configured": bool(config.token),
                            "credential_expires_at": config.expires_at.isoformat()
                            if config.expires_at
                            else None,
                            "network_requests": 0,
                        }
                    )
                )
                return
            with ApprenticeSource(config) as source:
                capabilities = source.capabilities()
                result = {
                    "source_id": source.config.source_id,
                    "schema_version": capabilities["schema_version"],
                    "capabilities": capabilities["capabilities"],
                    "read_only": True,
                }
                if options["inventory"]:
                    items, _ = source.snapshot()
                    result["modules"] = [
                        {
                            "id": item.external_id,
                            "op": item.op,
                            "component_count": item.payload.component_count if item.payload else None,
                        }
                        for item in items
                    ]
                result["metrics"] = vars(source.metrics)
                self.stdout.write(json.dumps(result))
        except SourceError as exc:
            # Never include transport exception text, tokens or connection URLs.
            raise CommandError("LMS connection check: " + exc.code) from None

"""Add the KBC faculty (bios, LinkedIn, photos) as approved in-house instructors.

Safe to run again: creates missing rows and fills missing public profile fields.
Existing local names, photos, profile details and approval decisions take precedence.
Photos are copied from kentbusinesscollege.com into our Azure container.

    python manage.py import_kbc_faculty            # everything
    python manage.py import_kbc_faculty --no-photos
"""

from django.core.management.base import BaseCommand

from apps.catalog import faculty


class Command(BaseCommand):
    help = "Add KBC faculty and fill missing public profile fields without replacing local edits."

    def add_arguments(self, parser):
        parser.add_argument("--no-photos", action="store_true", help="Skip copying photos to Azure.")

    def handle(self, *args, **opts):
        from core import storage

        copy = not opts["no_photos"] and storage.configured()
        if not opts["no_photos"] and not copy:
            self.stdout.write(self.style.WARNING("Azure storage is not configured: photos skipped."))
        made = 0
        for entry in faculty.load():
            has_photo = copy and faculty.copy_photo(entry["slug"], entry["photo"])
            if copy and not has_photo:
                self.stdout.write(self.style.WARNING(f"Photo not copied for {entry['name']}."))
            _, created = faculty.upsert(entry, has_photo=has_photo)
            made += created
            self.stdout.write(f"{'added' if created else 'updated'}: {entry['name']}")
        self.stdout.write(self.style.SUCCESS(f"Done. {made} added."))

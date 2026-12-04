"""Add the KBC skills coaches for the public /co-instructors page.

Safe to run again. Photos come from apps/catalog/data/coaches/<slug>.webp and are uploaded
to our Azure container. A coach who is already on the faculty keeps their own details.

    python manage.py import_kbc_coaches
    python manage.py import_kbc_coaches --no-photos
"""

from django.core.management.base import BaseCommand

from apps.catalog import faculty


class Command(BaseCommand):
    help = "Add or refresh the KBC skills coaches."

    def add_arguments(self, parser):
        parser.add_argument("--no-photos", action="store_true", help="Skip uploading photos to Azure.")

    def handle(self, *args, **opts):
        from core import storage

        copy = not opts["no_photos"] and storage.configured()
        if not opts["no_photos"] and not copy:
            self.stdout.write(self.style.WARNING("Azure storage is not configured: photos skipped."))
        made = 0
        for order, entry in enumerate(faculty.load_coaches()):
            has_photo = copy and faculty.upload_coach_photo(entry["slug"])
            if copy and not has_photo:
                self.stdout.write(self.style.WARNING(f"Photo not uploaded for {entry['name']}."))
            _, created = faculty.upsert_coach(entry, order=order, has_photo=has_photo)
            made += created
            self.stdout.write(f"{'added' if created else 'updated'}: {entry['name']}")
        self.stdout.write(self.style.SUCCESS(f"Done. {made} added."))

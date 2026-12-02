"""Add default wording for an individual's live place (insert only)."""

from django.db import migrations

ROWS = {
    "personal_live_booked": (
        "You have a place: {course}",
        "Your live place for {course} is confirmed. Your sessions are in Live sessions.",
    ),
}


def insert(apps, schema_editor):
    Template = apps.get_model("engagement", "NotificationTemplate")
    for code, (title, body) in ROWS.items():
        Template.objects.using(schema_editor.connection.alias).get_or_create(
            code=code, defaults={"title": title, "body": body, "email_enabled": True}
        )


class Migration(migrations.Migration):
    dependencies = [("engagement", "0015_live_certificate_notices")]
    operations = [migrations.RunPython(insert, migrations.RunPython.noop)]

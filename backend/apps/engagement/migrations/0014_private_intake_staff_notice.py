"""Add default wording for the staff notice about a new private intake request (insert only)."""

from django.db import migrations

ROWS = {
    "staff_private_intake_new": (
        "Private intake request: {course}",
        "{company} asks for a private intake for about {people} people.",
    ),
}


def insert(apps, schema_editor):
    Template = apps.get_model("engagement", "NotificationTemplate")
    for code, (title, body) in ROWS.items():
        Template.objects.using(schema_editor.connection.alias).get_or_create(
            code=code, defaults={"title": title, "body": body, "email_enabled": False}
        )


class Migration(migrations.Migration):
    dependencies = [("engagement", "0013_ticket_company_topics")]
    operations = [migrations.RunPython(insert, migrations.RunPython.noop)]

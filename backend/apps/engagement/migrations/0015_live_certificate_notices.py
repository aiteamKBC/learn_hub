"""Add default wording for live course certificates (insert only)."""

from django.db import migrations

ROWS = {
    "corporate_live_certificate": (
        "New certificate: {course}",
        "You earned {part} for {course}. It is in My live training.",
    ),
    "corporate_live_certificates_summary": (
        "Live certificates for {course}",
        "{earned} of {total} employees earned the certificate of completion.",
    ),
}


def insert(apps, schema_editor):
    Template = apps.get_model("engagement", "NotificationTemplate")
    for code, (title, body) in ROWS.items():
        Template.objects.using(schema_editor.connection.alias).get_or_create(
            code=code, defaults={"title": title, "body": body, "email_enabled": True}
        )


class Migration(migrations.Migration):
    dependencies = [("engagement", "0014_private_intake_staff_notice")]
    operations = [migrations.RunPython(insert, migrations.RunPython.noop)]

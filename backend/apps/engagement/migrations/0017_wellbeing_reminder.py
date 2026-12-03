"""Add default wording for the weekly wellbeing check-in reminder (insert only)."""

from django.db import migrations

ROWS = {
    "wellbeing_reminder": (
        "Your wellbeing check-in for {quarter}",
        "You haven't done your wellbeing check-in for {quarter} yet.",
    ),
}


def insert(apps, schema_editor):
    Template = apps.get_model("engagement", "NotificationTemplate")
    for code, (title, body) in ROWS.items():
        Template.objects.using(schema_editor.connection.alias).get_or_create(
            code=code, defaults={"title": title, "body": body, "email_enabled": False}
        )


class Migration(migrations.Migration):
    dependencies = [("engagement", "0016_personal_live_notice")]
    operations = [migrations.RunPython(insert, migrations.RunPython.noop)]

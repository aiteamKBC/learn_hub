"""Wordings for the refund review workflow: a learner's request reaches staff, and a
declined request is explained to the learner. Insert only: an existing row with the same
code is left exactly as staff edited it."""

from django.db import migrations

TEMPLATES = [
    (
        "refund_requested",
        "Refund requested",
        '{name} has asked for a refund of {amount} for "{course}". Review it in Sales.',
        False,
    ),
    (
        "refund_declined",
        "Refund request declined",
        'Your refund request for "{course}" was not approved. {note}',
        True,
    ),
]


def insert(apps, schema_editor):
    Template = apps.get_model("engagement", "NotificationTemplate")
    db = schema_editor.connection.alias
    for code, title, body, email in TEMPLATES:
        Template.objects.using(db).get_or_create(
            code=code, defaults={"title": title, "body": body, "email_enabled": email}
        )


class Migration(migrations.Migration):
    dependencies = [("engagement", "0011_private_intake_notices")]

    operations = [migrations.RunPython(insert, migrations.RunPython.noop)]

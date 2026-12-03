"""C1 coach add-on: default wording for coaching notifications (insert only)."""

from django.db import migrations

ROWS = {
    "coaching_awaiting_coach": (
        "A learner needs a coach",
        "Someone bought coaching for {course}. Assign a coach.",
    ),
    "coaching_coach_assigned": (
        "Your coach is ready",
        "{coach} is your coach for {course}. Book your first session.",
    ),
    "coaching_new_learner": ("You have a new learner", "A new learner on {course} has been assigned to you."),
    "coaching_session_booked": ("New coaching session", "A learner booked a session with you on {when}."),
    "coaching_session_cancelled": ("Coaching session cancelled", "The session on {when} has been cancelled."),
    "coaching_new_message": ("New coaching message", "{name} sent you a message."),
}


def insert(apps, schema_editor):
    Template = apps.get_model("engagement", "NotificationTemplate")
    for code, (title, body) in ROWS.items():
        Template.objects.using(schema_editor.connection.alias).get_or_create(
            code=code,
            defaults={"title": title, "body": body, "email_enabled": code != "coaching_new_message"},
        )


class Migration(migrations.Migration):
    dependencies = [("engagement", "0017_wellbeing_reminder")]
    operations = [migrations.RunPython(insert, migrations.RunPython.noop)]

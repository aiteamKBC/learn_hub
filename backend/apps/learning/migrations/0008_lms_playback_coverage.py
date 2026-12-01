from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("learning", "0007_lms_local_rights")]
    operations = [
        migrations.AddField(
            model_name="lmsprogress", name="watched_intervals", field=models.JSONField(default=list)
        ),
        migrations.AddField(
            model_name="lmsprogress",
            name="last_heartbeat_at",
            field=models.DateTimeField(null=True, blank=True),
        ),
    ]

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("catalog", "0014_lms_local_mirror")]
    operations = [
        migrations.AddField(
            model_name="lmscourse", name="mapping_info", field=models.JSONField(default=dict)
        ),
        migrations.AddField(
            model_name="lmscourse", name="featured", field=models.BooleanField(default=False)
        ),
        migrations.AddField(
            model_name="lmscourse", name="sort_order", field=models.PositiveIntegerField(default=0)
        ),
    ]

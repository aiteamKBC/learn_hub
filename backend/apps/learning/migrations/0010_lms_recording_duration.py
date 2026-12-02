from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("learning", "0009_lms_entitlement_scope")]
    operations = [migrations.AddField(model_name="lmsprogress", name="duration_seconds", field=models.PositiveIntegerField(default=0))]

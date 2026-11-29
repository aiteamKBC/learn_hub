from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("commerce", "0013_plan_live_seat_cap_effective_at")]
    operations = [
        migrations.AddField(model_name="pricetier", name="is_template", field=models.BooleanField(default=True)),
        migrations.AddField(model_name="currency", name="rounding", field=models.CharField(max_length=12, default="natural", choices=[("natural", "Natural price"), ("nearest", "Nearest minor unit"), ("whole", "Round up to whole unit")])),
    ]

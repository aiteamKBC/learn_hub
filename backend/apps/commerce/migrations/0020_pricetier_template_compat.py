from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("commerce", "0019_tokenspend_paid_tokens_used")]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[
                migrations.RunSQL(
                    'ALTER TABLE "commerce"."price_tiers" ADD COLUMN IF NOT EXISTS '
                    '"is_template" boolean NOT NULL DEFAULT true',
                    reverse_sql=migrations.RunSQL.noop,
                ),
            ],
            state_operations=[
                migrations.AddField(
                    model_name="pricetier", name="is_template", field=models.BooleanField(default=True)
                ),
            ],
        ),
    ]

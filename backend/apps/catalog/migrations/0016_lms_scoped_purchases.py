"""Add Source token-price references only; stopped Bunny work is excluded."""

import django.db.models.deletion
import django.db.models.functions.datetime
from django.db import migrations, models

import core.models


class Migration(migrations.Migration):
    dependencies = [("catalog", "0015_lms_catalogue_mapping")]
    operations = [
        migrations.CreateModel(
            name="LmsTokenOffer",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        db_default=core.models.UUIDv7(), editable=False, primary_key=True, serialize=False
                    ),
                ),
                (
                    "created_at",
                    models.DateTimeField(
                        db_default=django.db.models.functions.datetime.Now(), editable=False
                    ),
                ),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("title", models.CharField(max_length=160)),
                ("component_ids", models.JSONField(default=list)),
                ("token_price", models.PositiveIntegerField()),
                ("is_active", models.BooleanField(default=False)),
                ("version", models.PositiveIntegerField(default=1)),
                (
                    "course",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="lms_token_offers",
                        to="catalog.course",
                    ),
                ),
                (
                    "source_course",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="token_offers",
                        to="catalog.lmscourse",
                    ),
                ),
            ],
            options={
                "db_table": 'catalog"."lms_token_offers',
            },
        ),
        migrations.AddIndex(
            model_name="lmstokenoffer",
            index=models.Index(fields=["source_course", "is_active", "id"], name="ix_lms_token_offers"),
        ),
    ]

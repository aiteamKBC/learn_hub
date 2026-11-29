"""Explicit package pricing modes. Approved for source control only; do not auto-apply."""
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("commerce", "0014_course_price_templates")]
    operations = [
        migrations.AddField(
            model_name="cashpackage", name="pricing_mode",
            field=models.CharField(max_length=10, choices=[("fixed", "Fixed price"), ("percentage", "Percentage discount")], default="fixed"),
        ),
        migrations.AddField(
            model_name="cashpackage", name="discount_bps",
            field=models.PositiveSmallIntegerField(null=True, blank=True),
        ),
        migrations.AlterField(
            model_name="cashpackage", name="price_tier",
            field=models.ForeignKey(to="commerce.pricetier", on_delete=django.db.models.deletion.PROTECT,
                                    related_name="cash_packages", null=True, blank=True),
        ),
        migrations.AddConstraint(
            model_name="cashpackage",
            constraint=models.CheckConstraint(
                name="ck_cpkg_pricing_mode",
                condition=(
                    models.Q(pricing_mode="fixed", price_tier__isnull=False, discount_bps__isnull=True)
                    | models.Q(pricing_mode="percentage", price_tier__isnull=True,
                               discount_bps__isnull=False, discount_bps__gte=1, discount_bps__lte=9999)
                ),
            ),
        ),
    ]

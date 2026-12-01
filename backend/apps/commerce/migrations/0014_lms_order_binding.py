from django.db import migrations,models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies=[('commerce','0013_plan_live_seat_cap_effective_at'),('catalog','0015_lms_catalogue_mapping')]
    operations=[
        migrations.AddField(model_name='orderitem',name='lms_source_course',field=models.ForeignKey(blank=True,null=True,on_delete=django.db.models.deletion.PROTECT,related_name='+',to='catalog.lmscourse')),
        migrations.AddField(model_name='orderitem',name='lms_source_revision',field=models.ForeignKey(blank=True,null=True,on_delete=django.db.models.deletion.PROTECT,related_name='+',to='catalog.lmscontentrevision')),
        migrations.AddField(model_name='orderitem',name='lms_scope',field=models.JSONField(default=dict)),
    ]

from django.db import migrations,models


class Migration(migrations.Migration):
    dependencies=[('learning','0008_lms_playback_coverage')]
    operations=[migrations.AddField(model_name='lmsaccess',name='entitlement_scope',field=models.JSONField(default=dict))]

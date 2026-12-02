"""Actual LMS assignment, with synthetic identities only in isolated local Postgres."""

import json
import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from allauth.account.models import EmailAddress
from django.conf import settings
from django.middleware.csrf import _get_new_csrf_string
from django.test import Client

from apps.catalog.lms_live import LiveSource
from apps.catalog.lms_models import LmsCourse
from apps.catalog.lms_registry import sync_registry
from apps.catalog.lms_source import SourceConfig
from apps.identity.models import User
from apps.learning.lms_services import grant
from apps.learning.lms_work_rules import engine
from apps.learning.lms_work_rules.booking_calendar import booking_date_restriction
from apps.learning.lms_work_rules.monthly_assignment import coaching_booking_windows
from core.tenancy import tenant_context


def main():
    assert all(settings.DATABASES[a]['HOST']=='127.0.0.1' and settings.DATABASES[a]['NAME']=='workspace_review' for a in ('default','owner'))
    assert settings.MAIL_MODE=='console'
    tag=uuid.uuid4().hex[:10];actors={}
    for role in ('staff','learner','other'):
        user=User.objects.create_user(f'work-{role}-{tag}@example.test',full_name=f'Local work {role} {tag}',is_staff=role=='staff')
        EmailAddress.objects.create(user=user,email=user.email,verified=True,primary=True)
        client=Client();client.force_login(user,backend='django.contrib.auth.backends.ModelBackend')
        actors[role]={'id':str(user.pk),'name':user.full_name,'cookie':client.cookies[settings.SESSION_COOKIE_NAME].value}
    with tenant_context(staff=True):
        sync_registry(actor=User.objects.get(pk=actors['staff']['id']))
        candidates=LmsCourse.objects.filter(source_present=True,source_metadata__component_types__contains=['assignment']).select_related('latest_revision','connection').order_by('external_id')
        chosen=None
        with LiveSource(SourceConfig.from_env()) as source:
            assert source.capabilities()['work_engine']==engine()
            for row in candidates[:15]:
                outline=source.outline(row.external_id)['payload']
                for item in [c for c in outline['components'] if c['type']=='assignment'][:2]:
                    activity=source.activity(row.external_id,item['id'])['payload'];policy=activity.get('work_requirements') or {}
                    if policy.get('engine')==engine() and policy.get('ksbs') and policy.get('topics'):
                        chosen=(row,activity);break
                if chosen:break
        assert chosen,'No native source assignment with its authored KSBs and topics was available'
        row,activity=chosen;policy=activity['work_requirements']
        row.delivery_kind='recorded';row.published_revision=row.latest_revision;row.save()
        access=grant(user=User.objects.get(pk=actors['learner']['id']),source_course=row,grant_key='local-work-'+tag)
    now=datetime.fromisoformat(policy['calendar']['today']);month=now.strftime('%Y-%m')
    day=coaching_booking_windows(month)[0][0]
    day=max(day,now.date()+timedelta(days=1))
    while booking_date_restriction(day,today=now.date()):day+=timedelta(days=1)
    starts=datetime.combine(day,datetime.min.time().replace(hour=11),tzinfo=ZoneInfo('Europe/London'))
    study=now.date()
    while booking_date_restriction(study,today=study):study-=timedelta(days=1)
    report={'actors':actors,'cookie_name':settings.SESSION_COOKIE_NAME,'csrf':_get_new_csrf_string(),
        'access_id':str(access.pk),'source_id':str(row.pk),'component_id':activity['id'],'topic_id':policy['topics'][0]['id'],
        'source_title':row.title or row.source_title,'source_external_id':row.external_id,'ksb':policy['ksbs'][0]['code'],
        'month':month,'study_date':study.isoformat(),'slot_start':starts.isoformat(),'slot_end':(starts+timedelta(hours=1)).isoformat()}
    print(json.dumps(report))

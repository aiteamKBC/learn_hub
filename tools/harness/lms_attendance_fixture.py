"""Synthetic local attendance on a real Source schedule; no provider calls/writes."""

import json
import uuid

from allauth.account.models import EmailAddress
from django.conf import settings
from django.middleware.csrf import _get_new_csrf_string
from django.test import Client
from django.utils import timezone

from apps.catalog.lms_live import LiveSource
from apps.catalog.lms_models import LmsCourse
from apps.catalog.lms_registry import sync_registry
from apps.catalog.lms_source import SourceConfig
from apps.identity.models import User
from apps.learning.lms_delivery import instant, scope_for, scoped_occurrences
from apps.learning.lms_services import grant
from core.tenancy import tenant_context


def main():
    assert all(settings.DATABASES[alias]['HOST']=='127.0.0.1' and settings.DATABASES[alias]['NAME']=='workspace_review' for alias in ('default','owner'))
    assert settings.MAIL_MODE=='console'
    tag=uuid.uuid4().hex[:10];actors={}
    for role in ('staff','learner','other'):
        user=User.objects.create_user(f'attendance-{role}-{tag}@example.test',full_name=f'Local attendance {role} {tag}',is_staff=role=='staff')
        EmailAddress.objects.create(user=user,email=user.email,verified=True,primary=True)
        client=Client();client.force_login(user,backend='django.contrib.auth.backends.ModelBackend')
        actors[role]={'id':str(user.pk),'name':user.full_name,'cookie':client.cookies[settings.SESSION_COOKIE_NAME].value}
    chosen=None
    with tenant_context(staff=True):
        sync_registry(actor=User.objects.get(pk=actors['staff']['id']))
        courses=LmsCourse.objects.filter(source_present=True,source_metadata__session_count__gt=0).select_related('connection','latest_revision').order_by('external_id')
        with LiveSource(SourceConfig.from_env()) as source:
            for row in courses[:30]:
                payload=source.delivery(row.external_id)['payload']
                scope=scope_for(row,delivery=payload);scope['delivery_kind']='live'
                sessions=scoped_occurrences(scope,payload)
                outline=source.outline(row.external_id)['payload']
                live={c['id'] for c in outline['components'] if c['type']=='live_session'}
                for session in sessions:
                    linked=live.intersection(session.get('component_ids',[]))
                    if len(linked)==1 and instant(session['end_at'])<timezone.now():
                        chosen=(row,scope,session,next(iter(linked)));break
                if chosen:break
        assert chosen,'No real ended Source session with a unique authored lecture was available'
        row,scope,session,component=chosen
        row.delivery_kind='live';row.published_revision=row.latest_revision
        row.mapping_info={**row.mapping_info,'delivery_scope':scope};row.save()
        access=grant(user=User.objects.get(pk=actors['learner']['id']),source_course=row,grant_key='local-attendance-'+tag)
    print(json.dumps({'actors':actors,'cookie_name':settings.SESSION_COOKIE_NAME,'csrf':_get_new_csrf_string(),
        'access_id':str(access.pk),'source_id':str(row.pk),'source_external_id':row.external_id,
        'source_title':row.title or row.source_title,'occurrence_id':session['id'],'session_number':session['session_number'],'component_id':component}))

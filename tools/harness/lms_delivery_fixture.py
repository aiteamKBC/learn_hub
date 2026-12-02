"""Source recording acceptance with synthetic actors only in verified local Postgres."""
import json
import uuid

from allauth.account.models import EmailAddress
from django.conf import settings
from django.middleware.csrf import _get_new_csrf_string
from django.test import Client

from apps.catalog.lms_live import LiveSource
from apps.catalog.lms_models import LmsCourse
from apps.catalog.lms_registry import sync_registry
from apps.catalog.lms_source import SourceConfig
from apps.identity.models import User
from apps.learning.lms_delivery import scope_for, scoped_occurrences
from apps.learning.lms_services import grant
from core.tenancy import tenant_context


def main():
    assert all(settings.DATABASES[a]['HOST']=='127.0.0.1' and settings.DATABASES[a]['NAME']=='workspace_review' for a in ('default','owner'))
    assert settings.MAIL_MODE=='console'
    actors={}
    tag=uuid.uuid4().hex[:10]
    for label in ('staff','learner','other'):
        user=User.objects.create_user(f'delivery-{label}-{tag}@example.test',full_name=f'Local delivery {label}',is_staff=label=='staff')
        EmailAddress.objects.create(user=user,email=user.email,verified=True,primary=True)
        client=Client();client.force_login(user,backend='django.contrib.auth.backends.ModelBackend')
        actors[label]={'id':str(user.pk),'cookie':client.cookies[settings.SESSION_COOKIE_NAME].value}
    chosen=None
    with tenant_context(staff=True):
        sync_registry(actor=User.objects.get(pk=actors['staff']['id']))
        courses=LmsCourse.objects.filter(source_present=True,source_metadata__session_count__gt=0).select_related('connection','latest_revision').order_by('external_id')
        with LiveSource(SourceConfig.from_env()) as source:
            assert source.capabilities()['delivery_references'] is True
            for row in list(courses[:30]):
                payload=source.delivery(row.external_id)['payload']
                scope=scope_for(row,delivery=payload)
                scoped=scoped_occurrences(scope,payload)
                for session in scoped:
                    asset=next((a for a in session.get('recordings',[]) if a['state']=='ready'),None)
                    if asset:
                        chosen=(row,payload,scope,session,asset);break
                if chosen:break
        assert chosen,'No source-ready recording in the declared delivery dates'
        row,payload,scope,session,asset=chosen
        row.delivery_kind='recorded';row.published_revision=row.latest_revision
        row.mapping_info={**row.mapping_info,'delivery_scope':scope};row.save()
        access=grant(user=User.objects.get(pk=actors['learner']['id']),source_course=row,grant_key='local-recording-'+tag)
    print(json.dumps({'actors':actors,'cookie_name':settings.SESSION_COOKIE_NAME,'csrf':_get_new_csrf_string(),
        'access_id':str(access.pk),'source_id':str(row.pk),'session_id':session['id'],'recording_id':asset['id'],
        'component_id':next(iter(session.get('component_ids',[])),''),'sessions':len(scoped),'title':row.title or row.source_title}))

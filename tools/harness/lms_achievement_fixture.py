"""Actual source reflection; owned synthetic identities only in isolated Postgres."""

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
from apps.learning.lms_reflection import required
from apps.learning.lms_services import grant
from apps.learning.lms_work_rules.reflection_policy import engine
from core import html
from core.tenancy import tenant_context


def main():
    assert all(settings.DATABASES[alias]['HOST']=='127.0.0.1' and settings.DATABASES[alias]['NAME']=='workspace_review' for alias in ('default','owner'))
    assert settings.MAIL_MODE=='console'
    tag=uuid.uuid4().hex[:10]
    actors={}
    for role in ('staff','learner','other'):
        user=User.objects.create_user(f'achievement-{role}-{tag}@example.test',full_name=f'Local reflection {role} {tag}',is_staff=role=='staff')
        EmailAddress.objects.create(user=user,email=user.email,verified=True,primary=True)
        client=Client();client.force_login(user,backend='django.contrib.auth.backends.ModelBackend')
        actors[role]={'id':str(user.pk),'name':user.full_name,'cookie':client.cookies[settings.SESSION_COOKIE_NAME].value}
    with tenant_context(staff=True):
        sync_registry(actor=User.objects.get(pk=actors['staff']['id']))
        candidates=LmsCourse.objects.filter(source_present=True,external_id='MOD-20260827124210374543').select_related('latest_revision','connection').order_by('external_id')
        chosen=None
        with LiveSource(SourceConfig.from_env()) as source:
            assert source.capabilities()['reflection_engine']==engine()
            for row in candidates[:30]:
                outline=source.outline(row.external_id)['payload']
                assert outline['reflection_engine']==engine()
                from apps.learning.lms_achievement import required_ids
                if len(required_ids(outline))!=1:continue
                for item in [c for c in outline['components'] if c['type']=='reading' and c.get('has_body') and not c.get('assets') and required(c)][:3]:
                    activity=source.activity(row.external_id,item['id'])['payload']
                    policy=activity.get('reflection_requirements') or {}
                    if policy.get('engine')==engine() and policy.get('ksbs') and item['id'] in required_ids(outline):
                        chosen=(row,activity);break
                if chosen:break
        assert chosen,'No actual source reading with reflection policy and programme KSBs was available'
        row,activity=chosen
        policy=activity['reflection_requirements']
        row.delivery_kind='recorded';row.published_revision=row.latest_revision;row.save()
        access=grant(user=User.objects.get(pk=actors['learner']['id']),source_course=row,grant_key='local-achievement-'+tag)
        from apps.catalog.lms_publishing import publish_listing
        from apps.commerce.models import CoursePrice
        from apps.learning.models import Enrollment
        from django.utils import timezone
        CoursePrice.objects.update_or_create(course_id=row.course_id,defaults={'is_free':True})
        publish_listing(row,actor=User.objects.get(pk=actors['staff']['id']))
        enrollment=Enrollment.objects.create(user_id=actors['learner']['id'],course_id=row.course_id,source='admin_grant',enrolled_at=timezone.now())
        access.enrollment=enrollment;access.save()
    report={'actors':actors,'cookie_name':settings.SESSION_COOKIE_NAME,'csrf':_get_new_csrf_string(),
        'access_id':str(access.pk),'source_id':str(row.pk),'component_id':activity['id'],
        'course_id':str(row.course_id),'source_title':row.title or row.source_title,'source_external_id':row.external_id,
        'ksb':policy['ksbs'][0]['code'],'ksb_title':html.plain(policy['ksbs'][0]['title']),
        'benefit':policy['benefits'][0],'study_date':policy['calendar']['today']}
    print(json.dumps(report))

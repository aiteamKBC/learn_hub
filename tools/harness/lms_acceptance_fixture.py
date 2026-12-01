"""Synthetic browser fixtures. Refuse every database except isolated local Postgres."""
import json
import sys
from django.conf import settings
from django.test import Client
from django.middleware.csrf import _get_new_csrf_string
from allauth.account.models import EmailAddress
from apps.identity.models import User
from apps.catalog.lms_models import LmsConnection,LmsCourse,LmsContentRevision
from apps.catalog.tests.test_lms_mirror import bundle
from apps.learning import lms_services
from core.tenancy import tenant_context


def main():
    assert all(settings.DATABASES[alias]['HOST']=='127.0.0.1' and settings.DATABASES[alias]['NAME']=='workspace_review' for alias in ('default','owner'))
    actors={}
    for label,is_staff in [('staff',True),('learner',False),('other',False)]:
        user,_=User.objects.get_or_create(email=f'lms-acceptance-{label}@example.test',defaults={'full_name':f'Acceptance {label}','is_staff':is_staff})
        EmailAddress.objects.get_or_create(user=user,email=user.email,defaults={'verified':True,'primary':True})
        client=Client();client.force_login(user,backend='django.contrib.auth.backends.ModelBackend')
        actors[label]={'id':str(user.pk),'cookie':client.cookies[settings.SESSION_COOKIE_NAME].value}
    connection,_=LmsConnection.objects.get_or_create(source_id='lms-acceptance')
    course,_=LmsCourse.objects.get_or_create(connection=connection,external_id='m1',defaults={'source_title':'Acceptance learning material','delivery_kind':'recorded'})
    content=bundle(title='Acceptance learning material')
    revision,_=LmsContentRevision.objects.get_or_create(source_course=course,fingerprint=content['fingerprint'],defaults={
        'payload':content['payload'],'source_as_of':content['source_as_of'],'component_count':2,'week_count':1,'supported':True})
    course.latest_revision=revision;course.published_revision=revision;course.save()
    course.title='';course.save(update_fields=['title'])
    with tenant_context(staff=True):
        access=lms_services.grant(user=User.objects.get(pk=actors['learner']['id']),source_course=course,grant_key='local-browser-acceptance')
        # Reset only this synthetic local fixture between acceptance runs.
        access.attempts.all().delete()
        access.progress.all().delete()
    print(json.dumps({'actors':actors,'csrf':_get_new_csrf_string(),'cookie_name':settings.SESSION_COOKIE_NAME,
        'access_id':str(access.pk),'source_id':str(course.pk),'component_id':'c1','quiz_component':'c2'}))


if __name__=='__main__':main()

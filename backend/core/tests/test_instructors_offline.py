"""Instructor management regression tests; no configured database or network."""
import sqlite3
import unittest
from contextlib import nullcontext
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock, patch
from uuid import uuid4

from django.db.backends.sqlite3.base import DatabaseWrapper
from django.utils import timezone

from apps.catalog import instructor_assignments, permissions, studio
from apps.identity import invites
from apps.payouts import services as payouts
from apps.platform.console import people
from core.errors import ServiceError


class AllocationTests(unittest.TestCase):
    def test_zero_weights_equal_and_mixed_weights_keep_zero(self):
        self.assertEqual(payouts.allocation_weights([('a', 0), ('b', 0)]), [('a', Decimal('.5')), ('b', Decimal('.5'))])
        self.assertEqual(dict(payouts.allocation_weights([('a', 0), ('b', 3700)]))['a'], 0)
        self.assertEqual(dict(payouts.allocation_weights([('a', 2000), ('b', 6000)]))['a'], Decimal('.25'))

    def test_discount_policy_and_gross_cap_preserved(self):
        args = dict(gross=200, list_gbp=1000, weight=Decimal('.5'), bps=8000)
        self.assertEqual(payouts.marketplace_amount(**args, discount_cuts_share=True), 160)
        self.assertEqual(payouts.marketplace_amount(**args, discount_cuts_share=False), 200)

    def test_preview_uses_canonical_weights_and_effective_rate(self):
        manager = Mock()
        manager.filter.return_value.exclude.return_value.values_list.return_value = [('other', 3000)]
        with patch.object(payouts.CourseInstructor, 'objects', manager), patch.object(payouts, 'preview_rate', return_value={
            'price_gbp_minor': 10001, 'instructor_bps': 8000, 'source': 'rule', 'rule': SimpleNamespace(name='Special'),
        }):
            result = payouts.preview_assignment(course_id='course', instructor_id='me', revenue_share_bps=1000)
        self.assertEqual(result['allocation_pct'], 25)
        self.assertEqual(result['allocated_gbp_minor'], 2500)
        self.assertEqual(result['instructor_gbp_minor'], 2000)
        self.assertEqual(result['platform_gbp_minor'], 500)
        self.assertEqual(result['rule_name'], 'Special')


class InvitationTests(unittest.TestCase):
    def setUp(self):
        self.invite = SimpleNamespace(id=uuid4(), pk=uuid4(), email='person@example.test', cancelled_at=None,
            accepted_at=None, expires_at=timezone.now() + timezone.timedelta(days=1), send_count=2, save=Mock())
        self.data = {'id': str(self.invite.id), 'email': self.invite.email, 'revision': 2}

    def test_valid_and_invalid_lifecycle(self):
        invites._validate_invite(self.invite, self.data)
        for field, value, code in [('cancelled_at', timezone.now(), 'invite_closed'),
                ('accepted_at', timezone.now(), 'invite_closed'), ('expires_at', timezone.now(), 'invite_expired'),
                ('send_count', 3, 'invite_replaced'), ('email', 'another@example.test', 'invite_invalid')]:
            with self.subTest(field=field):
                before = getattr(self.invite, field)
                setattr(self.invite, field, value)
                with self.assertRaises(ServiceError) as raised:
                    invites._validate_invite(self.invite, self.data)
                self.assertEqual(raised.exception.code, code)
                setattr(self.invite, field, before)
        with self.assertRaises(ServiceError):
            invites._validate_invite(None, self.data)

    def test_legacy_link_requires_resend(self):
        with self.assertRaises(ServiceError) as raised:
            invites.read_token(invites.make_token(email=self.invite.email, invited_by=SimpleNamespace(id=uuid4())))
        self.assertEqual(raised.exception.code, 'invite_invalid')

    def test_duplicate_invite_never_emails_or_creates_row(self):
        manager = Mock()
        manager.filter.return_value.first.return_value = self.invite
        with patch.object(invites.InstructorInvite, 'objects', manager), patch.object(invites, '_lock_email'), patch.object(invites, '_check_invitable'), patch.object(invites, '_email') as email:
            with self.assertRaises(ServiceError) as raised:
                invites.send_invite.__wrapped__(email='PERSON@example.test', name='', invited_by=Mock())
            self.assertEqual(raised.exception.code, 'invite_exists')
            manager.create.assert_not_called()
            email.assert_not_called()

    def test_resend_checks_current_locked_row(self):
        manager = Mock()
        closed = SimpleNamespace(accepted_at=timezone.now(), cancelled_at=None)
        manager.select_for_update.return_value.get.return_value = closed
        with patch.object(invites.InstructorInvite, 'objects', manager), patch.object(invites, '_lock_email'), patch.object(invites, '_email') as email:
            with self.assertRaises(ServiceError):
                invites.resend.__wrapped__(invite=self.invite, by=Mock())
            email.assert_not_called()

    def test_accept_preserves_identity_and_existing_fee(self):
        user = SimpleNamespace(id=uuid4(), pk=uuid4(), email=self.invite.email, is_active=True, anonymized_at=None)
        profile = SimpleNamespace(status='pending', approved_at=None, public_slug='', platform_fee_bps=1700, save=Mock())
        invite_manager, profile_manager, user_manager = Mock(), Mock(), Mock()
        user_manager.select_for_update.return_value.get.return_value = user
        invite_manager.select_for_update.return_value.filter.return_value.first.return_value = self.invite
        profile_manager.select_for_update.return_value.get_or_create.return_value = (profile, False)
        with patch.object(invites, 'read_token', return_value=self.data), patch.object(invites, '_lock_email'), patch.object(invites, 'tenant_context', return_value=nullcontext()), patch.object(invites.InstructorInvite, 'objects', invite_manager), patch.object(invites.InstructorProfile, 'objects', profile_manager), patch.object(invites.User, 'objects', user_manager), patch('apps.engagement.notify.notify'), patch.object(payouts, 'default_fee_bps') as default:
            self.assertIs(invites.accept.__wrapped__(token='token', user=user), profile)
            self.assertEqual(profile.platform_fee_bps, 1700)
            self.assertEqual(profile.status, 'approved')
            default.assert_not_called()
            user_manager.create.assert_not_called()
            invite_manager.filter.assert_not_called()
            self.assertIsNotNone(self.invite.accepted_at)

    def test_wrong_account_cannot_accept(self):
        with patch.object(invites, 'read_token', return_value=self.data):
            with self.assertRaises(ServiceError) as raised:
                invites.accept.__wrapped__(token='token', user=SimpleNamespace(email='other@example.test', is_active=True, anonymized_at=None))
        self.assertEqual(raised.exception.code, 'wrong_account')


class AssignmentTests(unittest.TestCase):
    def test_bulk_rejects_duplicate_ids_before_writing(self):
        manager = Mock()
        manager.select_for_update.return_value.filter.return_value.first.return_value = SimpleNamespace(status='approved')
        a = SimpleNamespace(course_id=uuid4())
        with patch.object(instructor_assignments.InstructorProfile, 'objects', manager), patch.object(instructor_assignments.CourseInstructor, 'save') as save:
            with self.assertRaises(ServiceError):
                instructor_assignments.save_assignments.__wrapped__(user_id=uuid4(), assignments=[a, a])
            save.assert_not_called()

    def test_existing_assignment_is_not_silently_overwritten(self):
        course_id = uuid4()
        profiles, courses, links = Mock(), Mock(), Mock()
        profiles.select_for_update.return_value.filter.return_value.first.return_value = SimpleNamespace(status='approved')
        courses.select_for_update.return_value.filter.return_value.order_by.return_value = [SimpleNamespace(id=course_id)]
        links.filter.return_value = [SimpleNamespace(course_id=course_id)]
        with patch.object(instructor_assignments.InstructorProfile, 'objects', profiles), patch.object(instructor_assignments.Course, 'objects', courses), patch.object(instructor_assignments.CourseInstructor, 'objects', links):
            with self.assertRaises(ServiceError) as raised:
                instructor_assignments.save_assignments.__wrapped__(user_id=uuid4(), assignments=[SimpleNamespace(course_id=course_id)])
        self.assertEqual(raised.exception.code, 'assignment_changed')

    def test_last_instructor_cannot_be_removed(self):
        courses, links = Mock(), Mock()
        link = Mock()
        links.filter.return_value.filter.return_value.first.return_value = link
        links.filter.return_value.exclude.return_value.exists.return_value = False
        with patch.object(instructor_assignments.Course, 'objects', courses), patch.object(instructor_assignments.CourseInstructor, 'objects', links):
            with self.assertRaises(ServiceError):
                instructor_assignments.remove_assignment.__wrapped__(user_id=uuid4(), course_id=uuid4())
        link.delete.assert_not_called()


class StudioPermissionsTests(unittest.TestCase):
    def test_unapproved_or_suspended_instructor_is_rejected(self):
        manager = Mock()
        manager.filter.return_value.exists.return_value = False
        with patch('apps.identity.models.InstructorProfile.objects', manager):
            with self.assertRaises(ServiceError):
                permissions.ensure_active(SimpleNamespace(is_active=True))

    def test_globally_suspended_account_is_rejected(self):
        with self.assertRaises(ServiceError):
            permissions.ensure_active(SimpleNamespace(is_active=False))

    def test_course_limit_zero_and_coupon_denial(self):
        with patch.object(permissions, 'for_user', return_value={'max_courses': 0, 'can_create_coupons': False}), patch.object(permissions.CourseInstructor, 'objects') as links:
            links.filter.return_value.values.return_value.distinct.return_value.count.return_value = 0
            with self.assertRaises(ServiceError):
                permissions.check_course_limit(SimpleNamespace(id=uuid4()))
            with self.assertRaises(ServiceError):
                permissions.check_coupons(SimpleNamespace(id=uuid4()))

    def test_inbox_query_requires_approved_active_marketplace_link(self):
        manager = Mock()
        manager.filter.return_value.values_list.return_value = []
        request = SimpleNamespace(user=Mock(), org_id=None)
        with patch.object(studio.CourseInstructor, 'objects', manager):
            self.assertEqual(studio._my_course_ids(request), [])
        self.assertEqual(manager.filter.call_args.kwargs['user__instructor_profile__status'], 'approved')
        self.assertEqual(manager.filter.call_args.kwargs['course__ownership'], 'instructor')
        self.assertTrue(manager.filter.call_args.kwargs['user__is_active'])

    def test_certificate_changes_require_permission(self):
        request = SimpleNamespace(user=SimpleNamespace(id=uuid4()))
        with patch.object(studio, 'editable', return_value=SimpleNamespace(ownership='instructor')), patch.object(permissions, 'for_user', return_value={'can_issue_certificates': False}), patch('apps.catalog.certificates.set_course_template') as save:
            with self.assertRaises(ServiceError):
                studio.set_course_certificate_template(request, str(uuid4()), SimpleNamespace(template_id=None))
            save.assert_not_called()


class UniqueStudentsTests(unittest.TestCase):
    def test_sql_counts_people_once_across_courses_and_company_enrollments(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.executescript('''
            ATTACH DATABASE ':memory:' AS catalog;
            ATTACH DATABASE ':memory:' AS learning;
            CREATE TABLE catalog.course_instructors (id text, user_id text, course_id text);
            CREATE TABLE catalog.courses (id text, deleted_at text);
            CREATE TABLE learning.enrollments (id text, user_id text, course_id text);
            INSERT INTO catalog.courses VALUES ('c1', NULL), ('c2', NULL), ('c3', 'deleted');
            INSERT INTO catalog.course_instructors VALUES ('1','teacher','c1'),('2','teacher','c2'),('3','teacher','c3');
            INSERT INTO learning.enrollments VALUES ('1','student','c1'),('2','student','c1'),('3','student','c2'),('4','other','c2'),('5','deleted-course-only','c3');
        ''')
        compiler = DatabaseWrapper({'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'})
        from django.db.models import Count
        query = people.CourseInstructor.objects.filter(user_id__in=['00000000-0000-0000-0000-000000000001'], course__deleted_at__isnull=True).values('user_id').annotate(n=Count('course_id', distinct=True), s=Count('course__enrollments__user_id', distinct=True))
        sql, _ = query.query.get_compiler(connection=compiler).as_sql()
        rows = db.execute(sql.replace('%s', '?'), ['teacher']).fetchall()
        self.assertEqual(rows, [('teacher', 2, 2)])


class PublishPermissionTests(unittest.TestCase):
    def test_publish_without_review_is_enforced_in_canonical_service(self):
        from apps.catalog import services
        for ownership, permitted, expect_review in [('instructor', False, True), ('instructor', True, False), ('organization', True, True)]:
            with self.subTest(ownership=ownership, permitted=permitted):
                version = SimpleNamespace(id=uuid4(), course=SimpleNamespace(ownership=ownership, live_version_id=None, title='Course'), save=Mock())
                by = SimpleNamespace(full_name='Teacher', email='teacher@example.test')
                with patch.object(services, '_editable'), patch.object(services, 'publish_checklist', return_value=[]), patch.object(services, '_tell_staff'), patch.object(services, '_publish', return_value=version) as publish, patch.object(permissions, 'publishes_without_review', return_value=permitted):
                    services.submit.__wrapped__(version=version, by=by)
                    self.assertEqual(publish.called, not expect_review)
                    if expect_review:
                        self.assertEqual(version.status, 'in_review')

    def test_drm_permission_restricts_default_library(self):
        manager = Mock()
        with patch.object(permissions.VideoLibrary, 'objects', manager), patch.object(permissions, 'for_user', return_value={'can_use_drm': False}):
            permissions.default_library(SimpleNamespace(id=uuid4()), SimpleNamespace(ownership='instructor'))
        manager.filter.return_value.filter.assert_called_once_with(protection_level='standard')

class InstructorLifecycleTests(unittest.TestCase):
    def test_teaching_suspension_never_updates_shared_identity(self):
        manager = Mock()
        profile = SimpleNamespace(pk=uuid4())
        with patch.object(people, 'staff'), patch.object(people, 'get_object_or_404', return_value=profile), patch.object(people.InstructorProfile, 'objects', manager), patch.object(people.User, 'objects') as users, patch.object(people, 'notify'), patch.object(people, 'audit_request') as audit:
            result = people.suspend_instructor.__wrapped__(SimpleNamespace(user=Mock()), uuid4(), SimpleNamespace(reason='Teaching policy review'))
            self.assertEqual(result, {'status': 'suspended'})
            self.assertEqual(set(manager.filter.return_value.update.call_args.kwargs), {'status', 'updated_at'})
            users.assert_not_called()
            users.filter.assert_not_called()
            self.assertEqual(audit.call_args.args[-1]['scope'], 'teaching')

    def test_empty_suspension_reason_is_rejected(self):
        with patch.object(people, 'staff'), patch.object(people, 'get_object_or_404'), patch.object(people.InstructorProfile, 'objects') as profiles:
            with self.assertRaises(ServiceError):
                people.suspend_instructor.__wrapped__(Mock(), uuid4(), SimpleNamespace(reason='  '))
            profiles.filter.assert_not_called()

    def test_approval_requires_pending_state_and_preserves_fee(self):
        profile = SimpleNamespace(user_id=uuid4(), public_slug='existing', platform_fee_bps=1700, save=Mock())
        with patch.object(people, 'staff'), patch.object(people, 'get_object_or_404', return_value=profile) as lookup, patch.object(people.InstructorProfile, 'objects'), patch.object(people, 'notify'), patch.object(people, 'audit_request'), patch.object(payouts, 'default_fee_bps') as default:
            people.decide_instructor.__wrapped__(Mock(), str(profile.user_id), SimpleNamespace(approve=True, reason=''))
            self.assertEqual(lookup.call_args.kwargs['status'], 'pending')
            self.assertEqual(profile.platform_fee_bps, 1700)
            default.assert_not_called()

    def test_invite_first_send_legacy_row_still_works_but_resend_revokes_it(self):
        invite = SimpleNamespace(email='a@example.test', accepted_at=None, cancelled_at=None, expires_at=timezone.now() + timezone.timedelta(days=1), send_count=1)
        invites._validate_invite(invite, {'email': invite.email})
        invite.send_count = 2
        with self.assertRaises(ServiceError):
            invites._validate_invite(invite, {'email': invite.email})

    def test_assignment_precision_rejects_nan_and_sub_basis_points(self):
        from pydantic import ValidationError
        for value in [float('nan'), float('inf'), -1, 101, 1.001]:
            with self.subTest(value=value), self.assertRaises(ValidationError):
                people.ConsoleInstructorCourseIn(course_id=uuid4(), revenue_share_pct=value)

    def test_preview_rejects_invalid_values_without_database_access(self):
        for value in [float('nan'), float('inf'), -1, 101]:
            with patch.object(people, 'staff'), self.subTest(value=value), self.assertRaises(ServiceError):
                people.instructor_assignment_preview(Mock(), uuid4(), uuid4(), value)

    def test_global_coupon_setting_and_default_limit_affect_filters(self):
        compiler = DatabaseWrapper({'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'})
        def sql(query):
            return query.get_compiler(connection=compiler).as_sql()
        with patch.object(people.platform, 'get_setting', return_value=False):
            filtered = people._instructors('', '', 'no_coupons').query
            unfiltered = people._instructors('', '', '').query
            self.assertEqual(sql(filtered), sql(unfiltered))
        with patch.object(people.platform, 'get_setting', return_value=10):
            self.assertEqual(sql(people._instructors('', '', 'course_limit').query), sql(people._instructors('', '', '').query))


class ConfiguredPermissionTests(unittest.TestCase):
    def test_inherited_limit_and_coupon_preference_survive_platform_policy(self):
        row = SimpleNamespace(can_publish_without_review=False, can_create_coupons=True, can_use_drm=False,
                              can_issue_certificates=True, max_courses=None)
        manager = Mock()
        manager.filter.return_value.first.return_value = row
        with patch.object(permissions.InstructorPermission, 'objects', manager), patch('apps.platform.services.get_setting', side_effect=lambda key: 10 if key == 'instructors.default_max_courses' else False):
            configured = permissions.configured_for_user(uuid4())
            effective = permissions.for_user(uuid4())
        self.assertIsNone(configured['max_courses'])
        self.assertTrue(configured['can_create_coupons'])
        self.assertEqual(effective['max_courses'], 10)
        self.assertFalse(effective['can_create_coupons'])


class InstructorCoursePickerTests(unittest.TestCase):
    def test_search_is_server_side_and_excludes_existing_assignments(self):
        from unittest.mock import MagicMock
        user_id = uuid4()
        rows = MagicMock()
        rows.exclude.return_value = rows
        rows.filter.return_value = rows
        rows.order_by.return_value.values.return_value.iterator.return_value = [
            {"id": uuid4(), "title": "Test compliance", "status": "published"},
        ]
        with patch.object(people, "staff"), patch.object(people.Course, "objects") as courses:
            courses.filter.return_value = rows
            result = people.instructor_course_options(Mock(), q="  test comp  ", user_id=user_id)
        courses.filter.assert_called_once_with(deleted_at__isnull=True, ownership="instructor")
        rows.exclude.assert_called_once_with(instructor_links__user_id=user_id)
        rows.filter.assert_not_called()
        rows.order_by.return_value.values.return_value.iterator.assert_called_once_with(chunk_size=500)
        rows.order_by.assert_called_once_with("title", "id")
        self.assertEqual(result[0]["title"], "Test compliance")

    def test_whitespace_search_returns_available_courses_without_title_filter(self):
        from unittest.mock import MagicMock
        rows = MagicMock()
        with patch.object(people, "staff"), patch.object(people.Course, "objects") as courses:
            courses.filter.return_value = rows
            people.instructor_course_options(Mock(), q="   ")
        rows.filter.assert_not_called()
        rows.exclude.assert_not_called()


class SmartInstructorSearchTests(unittest.TestCase):
    def test_shared_frontend_backend_ranking_cases(self):
        import json
        from pathlib import Path

        from apps.catalog.instructor_search import search_courses
        cases = json.loads((Path(__file__).resolve().parents[3] / "tools/harness/instructor_search_cases.json").read_text())
        for case in cases:
            with self.subTest(case=case["name"]):
                rows = [{"title": title, "id": str(i)} for i, title in enumerate(case["titles"])]
                self.assertEqual([r["title"] for r in search_courses(iter(rows), case["query"])], case["expected"])

    def test_matches_beyond_first_page_and_caps_result(self):
        from apps.catalog.instructor_search import search_courses
        rows = [{"id": str(i), "title": f"Course {i}"} for i in range(100)]
        rows.append({"id": "target", "title": "Python Essentials"})
        self.assertEqual(search_courses(iter(rows), "pyhton")[0]["id"], "target")
        self.assertEqual(len(search_courses(iter(rows), "course")), 50)

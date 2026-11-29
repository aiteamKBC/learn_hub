"""Execute classification SQL against disposable in-memory SQLite, never configured databases."""
import sqlite3
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
from uuid import uuid4

from django.db.backends.sqlite3.base import DatabaseWrapper

from apps.identity.selectors import learner_accounts
from apps.platform.console import people
from core.errors import ServiceError


class LearnerClassificationTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.compiler_connection = DatabaseWrapper({'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'})
        for schema in ('identity', 'learning', 'org', 'commerce', 'platform'):
            self.db.execute(f"ATTACH DATABASE ':memory:' AS {schema}")
        self.db.executescript('''
            CREATE TABLE identity.users (id text, email text, full_name text, is_staff bool,
                is_superuser bool, is_active bool, anonymized_at text);
            CREATE TABLE identity.instructor_profiles (id text, user_id text);
            CREATE TABLE learning.enrollments (id text, user_id text, org_id text, status text);
            CREATE TABLE org.org_members (id text, user_id text, org_id text, role text, removed_at text);
            CREATE TABLE commerce.subscriptions (id text, user_id text, org_id text);
            CREATE TABLE platform.content_entitlements (id text, user_id text);
        ''')

    def user(self, name, staff=False, active=True, deleted=None):
        self.db.execute('INSERT INTO identity.users VALUES (?, ?, ?, ?, 0, ?, ?)',
                        (name, name + '@example.test', name, staff, active, deleted))

    def result(self, scope='', enrolment='', status='', q=''):
        query = people._students(q, status, enrolment, scope).values_list('full_name', flat=True)
        sql, params = query.query.get_compiler(connection=self.compiler_connection).as_sql()
        return {row[0] for row in self.db.execute(sql.replace('%s', '?'), params)}

    def test_roles_learning_evidence_and_union_without_duplicates(self):
        for name in ('personal', 'teacher', 'admin', 'employee', 'hybrid', 'staff', 'stafflearner'):
            self.user(name, staff=name.startswith('staff'))
        self.db.executescript('''
            INSERT INTO identity.instructor_profiles VALUES ('1', 'teacher');
            INSERT INTO identity.instructor_profiles VALUES ('2', 'hybrid');
            INSERT INTO org.org_members VALUES ('1', 'admin', 'org', 'admin', NULL);
            INSERT INTO org.org_members VALUES ('2', 'employee', 'org', 'learner', NULL);
            INSERT INTO org.org_members VALUES ('3', 'hybrid', 'org', 'learner', NULL);
            INSERT INTO org.org_members VALUES ('4', 'hybrid', 'org2', 'learner', NULL);
            INSERT INTO learning.enrollments VALUES ('1', 'hybrid', NULL, 'completed');
            INSERT INTO platform.content_entitlements VALUES ('1', 'stafflearner');
        ''')
        self.assertEqual(self.result(), {'personal', 'employee', 'hybrid', 'stafflearner'})
        self.assertEqual(self.result('personal'), {'personal', 'hybrid', 'stafflearner'})
        self.assertEqual(self.result('company'), {'employee', 'hybrid'})
        query = learner_accounts().values_list('id', flat=True)
        sql, params = query.query.get_compiler(connection=self.compiler_connection).as_sql()
        self.assertEqual(len(self.db.execute(sql.replace('%s', '?'), params).fetchall()), 4)

    def test_search_status_and_scoped_enrolment_filters(self):
        self.user('Ada', active=False)
        self.user('Deleted', active=False, deleted='2026-01-01')
        self.db.executescript('''
            INSERT INTO learning.enrollments VALUES ('1', 'Ada', 'org', 'active');
            INSERT INTO learning.enrollments VALUES ('2', 'Ada', NULL, 'revoked');
        ''')
        self.assertEqual(self.result('company', 'active', 'suspended', 'ADA@example'), {'Ada'})
        self.assertEqual(self.result('personal', 'any', q='Ada'), set())
        self.assertEqual(self.result('personal', 'none', q='Ada'), {'Ada'})
        self.assertEqual(self.result(status='deleted'), {'Deleted'})
        self.assertEqual(self.result(status='active'), set())

    def test_historical_company_and_personal_subscription_survive_role_changes(self):
        self.user('owner')
        self.db.executescript('''
            INSERT INTO org.org_members VALUES ('1', 'owner', 'org', 'owner', NULL);
            INSERT INTO learning.enrollments VALUES ('1', 'owner', 'org', 'revoked');
            INSERT INTO commerce.subscriptions VALUES ('1', 'owner', NULL);
        ''')
        self.assertEqual(self.result('personal'), {'owner'})
        self.assertEqual(self.result('company'), {'owner'})


class AccountSetupTests(unittest.TestCase):
    def create(self, setup, password=''):
        body = people.ConsoleStudentCreateIn(full_name='New Learner', email='New@example.test',
                                            setup=setup, temporary_password=password)
        return people.create_student.__wrapped__(Mock(), body)

    def test_invitation_uses_existing_setup_flow_and_never_verifies_email(self):
        user = SimpleNamespace(id=uuid4())
        with patch.object(people, 'staff'), patch.object(people, 'audit_request'), \
                patch.object(people.User, 'objects') as users, \
                patch('allauth.account.models.EmailAddress.objects') as addresses, \
                patch('allauth.account.forms.ResetPasswordForm') as form, \
                patch('apps.platform.services.get_setting', return_value=8):
            users.filter.return_value.exists.return_value = False
            users.create_user.return_value = user
            form.return_value.is_valid.return_value = True
            self.assertEqual(self.create('invitation'), {'id': user.id})
            self.assertIsNone(users.create_user.call_args.kwargs['password'])
            self.assertFalse(addresses.create.call_args.kwargs['verified'])
            form.return_value.save.assert_called_once()

    def test_temporary_password_validation_precedes_creation_and_sends_no_email(self):
        with patch.object(people, 'staff'), patch.object(people, 'audit_request'), \
                patch.object(people.User, 'objects') as users, \
                patch('allauth.account.models.EmailAddress.objects') as addresses, \
                patch('allauth.account.forms.ResetPasswordForm') as form, \
                patch('apps.platform.services.get_setting', return_value=8):
            users.filter.return_value.exists.return_value = False
            with self.assertRaises(ServiceError):
                self.create('temporary_password', 'short')
            users.create_user.assert_not_called()
            self.create('temporary_password', 'Unique-support-864!')
            self.assertFalse(addresses.create.call_args.kwargs['verified'])
            form.assert_not_called()

    def test_changed_email_is_unverified(self):
        user = SimpleNamespace(email='old@example.test')
        with patch.object(people.User, 'objects') as users, \
                patch('allauth.account.models.EmailAddress.objects') as addresses:
            users.filter.return_value.exists.return_value = False
            people._clean_account_fields(user=user, email='new@example.test')
            self.assertFalse(addresses.create.call_args.kwargs['verified'])


class StudentContractTests(unittest.TestCase):
    def test_list_kpis_and_export_share_filters(self):
        filters = {"q": "Ada", "status": "suspended", "enrolment": "none", "scope": "company"}
        query = Mock()
        query.order_by.return_value = []
        query.aggregate.return_value = {"total": 0, "active": 0, "suspended": 0, "new": 0, "before": 0}
        with patch.object(people, "staff"), patch.object(people, "audit_request"), \
                patch.object(people, "_students", return_value=query) as select, \
                patch.object(people, "_student_rows", return_value=[]):
            people.students(Mock(), **filters)
            people.student_kpis(Mock(), **filters)
            people.export_students(Mock(), **filters)
        self.assertEqual(select.call_count, 3)
        for call in select.call_args_list:
            self.assertEqual(call.args, ("Ada", "suspended", "none", "company"))

    def test_cursor_keeps_filters_and_returns_next_page(self):
        first, second = SimpleNamespace(id=uuid4()), SimpleNamespace(id=uuid4())
        query = Mock()
        query.filter.return_value = query
        query.order_by.return_value = [first, second]
        cursor = people.keyset.encode(uuid4())
        with patch.object(people, "staff"), patch.object(people, "_students", return_value=query), \
                patch.object(people, "_student_rows", return_value=[{"id": first.id}]):
            page = people.students(Mock(), q="Ada", scope="personal", cursor=cursor, limit=1)
        self.assertEqual(len(page["items"]), 1)
        self.assertEqual(page["next_cursor"], people.keyset.encode(first.id))
        query.filter.assert_called_once_with(id__lt=people.keyset.decode(cursor, 1)[0])

    def test_legacy_progress_mutations_are_not_registered(self):
        from core.api import api

        paths = api.get_openapi_schema()["paths"]
        self.assertNotIn("/api/v1/console/people/students/{user_id}/enrolments", paths)
        self.assertNotIn("/api/v1/console/people/students/{user_id}/enrolments/{enrolment_id}", paths)
        for endpoint in ("/api/v1/console/subscribers", "/api/v1/console/certificates/issued"):
            self.assertIn("user", {param["name"] for param in paths[endpoint]["get"]["parameters"]})

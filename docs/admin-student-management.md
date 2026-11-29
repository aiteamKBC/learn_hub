# Admin Student Management — enhance_diaa

## Behavior

Students uses a read-only identity selector shared with the canonical Enrolments picker and grant validation. There is no separate student role column in this repository, so the selector uses the existing staff/superuser flags, instructor profile, organization member roles and learning evidence:

- Personal: ordinary marketplace accounts without staff, teaching or current company roles; plus any account with personal enrolment, content entitlement or personal subscription history.
- Company: current learner/manager memberships or company enrolment history. Company owner/admin roles alone do not classify an account as a learner.
- Combined: the union, with one row per account. Teaching and administrative roles do not exclude an account with learning evidence. Historical revoked/expired access remains discoverable. Classification never grants content access.

Name/email search and cursor pagination remain server-side. Scope, status and enrolment filters are shared by list, KPIs and CSV export. Enrolment counts/progress follow the selected scope and exclude revoked/superseded rows. The 5,000-row CSV limit is disclosed when reached. Account status is distinct from course access and email verification.

The detail sheet has Overview, Courses, Orders, Subscription, Token Wallet, Certificates and Activity. Existing order, subscriber, wallet and certificate APIs are reused; subscriber/certificate reads now accept an exact user ID. Personal subscriptions are separated from company-managed access. Overview totals cover all records, while Courses (200), Activity (30) and Wallet grants (50) disclose their existing display bounds. Orders, subscriptions and certificates retain cursor pagination.

Course grants and access management render the existing canonical Enrolments forms, with the student preselected. Duration permissions, reasons, company checks, duplicate handling, standalone manual-grant restrictions, revoke and restore all stay in the canonical services. Legacy Students grant/progress mutation routes and frontend hooks have been removed. No progress, purchases, certificates, independent rights or company membership is rewritten by these changes.

New accounts default to the existing allauth password-reset/setup email flow in the UI. They start with an unusable password and unverified email. The temporary-password option validates the platform password policy and also leaves email unverified. Email edits no longer silently verify the replacement address. Setup does not invite the person to teach or alter company memberships. Suspension blocks account access; reactivation does not renew or restore course rights; deletion anonymizes the account without cancelling billing, refunding purchases or deleting history. The confirmation dialogs explain these distinctions.

## Validation and boundaries

- `backend/venv/Scripts/python.exe tools/check_students_offline.py`: 36 focused tests, with configured databases disabled and socket connections blocked. Classification SQL runs only in disposable in-memory SQLite. Account/email writes are mocked.
- Scoped Ruff, scoped frontend lint, TypeScript checks and the production build pass. Full frontend lint has existing warnings; no lint errors. The build reports existing chunk-size and mixed GSAP import warnings.
- API declarations copied from an offline OpenAPI export using cached openapi-typescript 7.13.0; unrelated declarations/order preserved.
- No model or migration changes, shared database writes, live emails or payments.

## Remaining verification / existing limitations

- PostgreSQL/RLS HTTP integration and real setup-email delivery were not exercised under the offline-only constraint. Updated integration expectations are included for an isolated test database run later.
- Temporary passwords do not have a forced-first-login rotation flag in the existing account model. The UI instructs secure sharing and rotation; no schema change was introduced.
- Existing global sign-in policy (`AccountAdapter.pre_login`) can mark email verified when the platform's verification requirement is disabled. This change never sets verification during creation/edit; changing that separate global policy is outside this scoped change.
- The existing bounded history endpoints have not been replaced with new history APIs. Full learning access management remains available in Enrolments.

The pre-existing staged `backend/core/test_runner.py` and `tools/harness/pricing_ui_smoke.py` changes are excluded from this commit.

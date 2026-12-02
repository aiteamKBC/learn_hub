# Temporary development workspaces

The **Workspace** control opens the existing learner, company, instructor and platform
areas using fixed demo identities. `/workspaces` lists the nine implemented workspaces:
personal learner, company learner, company admin, instructor, platform admin, HR,
executive, head of department and line manager.

While workspace preview is enabled, **Workspace** replaces **Log in** in the public
header, including before private activation. Login/signup pages and protected routes
send visitors to the workspace picker. In private mode a locked browser needs the private link
once before it can see or switch demo identities; the visible button grants no access.

The activation must run in the same browser/profile as the site. A grant in Edge does
not unlock Chrome or an incognito window. The locked page accepts the private link or
access key directly and explains the eight-hour lifetime. Activation reloads the picker
after the cookie is accepted, avoiding stale locked status from the initial page load.
Expired switches return to that form instead of leaving the picker stuck.

Switching creates a normal Django session and reloads the page after clearing the
selected company and staff preview context. API permissions, company membership and
Postgres RLS continue to apply. The company route guard also recognises the existing
HR, executive and scoped management responsibilities; this does not grant API access.

## Local development

The existing `config.settings.dev` actor mode is enabled by default. Open
`/workspaces` and choose a prepared role. Set `LEARNHUB_DEV_WORKSPACES=0` to return
to normal login locally. Never expose a DEBUG development server as a public service.

## Direct entry on the current test installation

The owner requested direct workspace switching during testing. Set
`LEARNHUB_WORKSPACE_PREVIEW_PUBLIC=1` alongside the existing preview configuration
to show the fixed workspace picker without a private activation link. The current
test installation uses this mode. New browser profiles and private windows work too.

Direct protected page links select the appropriate existing demo role (console,
studio, company or personal learning). The Workspace menu switches the nine fixed
roles. API requests still require the selected real session and enforce role checks,
company membership, CSRF and RLS. No arbitrary identity or permission is accepted.
Direct entry only applies with console email and test Stripe credentials.

Set `LEARNHUB_WORKSPACE_PREVIEW_PUBLIC=0` to restore private-link activation. Set
`LEARNHUB_WORKSPACE_PREVIEW=0` to restore ordinary login/signup. Existing demo
sessions without a valid private grant are rejected when direct entry is disabled.

## Private server preview

Production remains in `config.settings.prod`, with DEBUG disabled. Preview is off by
default. To enable it explicitly on the current test installation, configure:

```dotenv
LEARNHUB_WORKSPACE_PREVIEW=1
LEARNHUB_WORKSPACE_PREVIEW_SECRET=<random private value, at least 50 characters>
MAIL_MODE=console
```

Production startup refuses preview with a missing/short access secret, outbound mail,
or live Stripe credentials. The access secret belongs only in the backend's private
environment. It must never appear in VITE variables, repository files or shared logs.

An authorised operator supplies a private link in this format:

```text
https://learnhub.abcsolutions.ai/workspaces#workspace-access=<private-value>
```

The browser removes the fragment before activation and sends it by a CSRF-protected
POST. The server issues a signed, Secure, HttpOnly, SameSite=Strict cookie valid for
eight hours. Anonymous visitors without that grant cannot enumerate or switch accounts.
Disable workspace preview to restore the normal login interface.

In private mode, the deployment updater checks that anonymous requests receive 403
for the account list and an enabled, locked status with no actor. In explicit direct
test mode it checks the nine-role picker and confirms protected APIs still return401
until a real role session is selected. With preview disabled, it still
requires the development account route to be absent (404). Install the repository's
updated `tools/deploy/learnhub.py` in `/root/learnhub-deploy/learnhub.py` before the
first preview deployment; keep a private backup of the installed updater.

The role API accepts only fixed actor keys. It verifies the actual account, approved
instructor profile, active demo-company membership and responsibility before switching.
It never accepts arbitrary emails, user IDs, role claims or staff flags from the browser.
Missing or inconsistent demo identities are disabled in the picker.
The instructor uses a dedicated `workspace.instructor@learnhub.example` identity,
so a real instructor's application/approval changes cannot disable that workspace.
Preparing preview never changes an existing instructor's approval state.

## Prepare demo accounts

`prepare_workspace_preview` is a dry run unless `--apply` is supplied. Inspect the
target database fingerprint first, then pass that exact fingerprint to apply. The
command creates missing allowlisted demo accounts with unusable passwords, their
verified example-domain addresses, and the dedicated demo-company memberships needed
by these roles. It retains existing accounts and data, and refuses inconsistent roles.
It creates no purchases, enrolments or courses and sends no email.

```powershell
python manage.py prepare_workspace_preview
python manage.py prepare_workspace_preview --apply --expected-database <verified-fingerprint>
```

Do not run database tests or seeds against the shared server database. Feature tests
must use an isolated local or preview database with integrations disabled.

## Restore normal login

Set `LEARNHUB_WORKSPACE_PREVIEW=0` and restart the LearnHub services through the
deployment procedure. Workspace-created sessions are invalidated on their next request.
Rotating the private access secret also revokes existing preview grants and sessions.
**Exit workspace preview** clears the current grant and session immediately and returns
to the locked Workspace entry point while preview remains enabled. Existing
ordinary login accounts and their permissions are unchanged.

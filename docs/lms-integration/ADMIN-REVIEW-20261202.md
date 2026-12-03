# Admin course review ? 2 December 2026

Status: implemented and verified locally; not committed, published or deployed.
The normal 8000/5173 and public site still run the earlier PR45 release. The new
admin preview is at http://127.0.0.1:5187/console/courses?tab=lms-content and uses
isolated local Postgres, real read-only LMS content, and existing demo roles.

## Behaviour

- All courses separates From LMS from Created here. Source cards retain the real
  source programme/cohort/group/tutor/dates and latest source covers. Primary
  filters are search, programme, cohort and group; additional course-title,
  tutor, teaching/recording and visibility filters are collapsed.
- A source course opens its own full page. Four sections cover content, pricing,
  display and learners. Weeks and activity types are searchable; the selected
  activity shows actual source text/files/quiz definitions and source duration
  where supplied. Missing duration stays unknown; local estimates are labelled.
- Staff preview uses the existing assessment types and grader without creating
  attempts, progress, attendance, learner accounts or meeting joins. Delivery
  previews read the existing live/recording scope. External providers retain
  their own playback, sign-in and embedding requirements.
- Whole-course cash/tokens, optional activity token prices and optional weekly
  stages are reviewed together. Saving a draft does not publish it. The final
  Publish course/Publish changes button applies the saved configuration atomically.
  Source, coeditor, price-tier and listing conflicts require another review.
  Superseded activity offers stop new sales on publication; purchased identities
  and existing learner rights remain. Hide is immediate; source archive is local.
- Display settings include title, caption, image, category, programme, home
  feature and order. Home inclusion now follows the saved home-feature choice.
- Local text/title edits can follow source or protect only edited fields.
  Explicitly frozen components/weeks retain their definition/structure locally,
  including a frozen quiz definition. Restoring source removes the local override.
  Files remain source references: freezing does not copy or version media bytes,
  and removed source files can become unavailable. Source types, marking rules and
  media references are not rewritten by the local text editor.
- Add course creates native weekly sections and opens the existing local authoring
  tools for material uploads. No new curriculum database/tables or migrations.

## Source extension required before live acceptance

Six narrowly scoped files in E:/LMS_v2/backend/content_export add aggregate Source
learner totals, exact teaching dates, recording readiness and a scoped cover grant.
They reuse the Source roster/date rules in forced read-only transactions. No Source
schema/data, Teams, storage objects, learners, messages or credentials were changed.

Those extensions are NOT deployed. Until they are deployed and the destination
catalogue is refreshed, real Source learner totals remain unavailable and teaching
filters cannot classify modules whose new facts are missing. Do not infer zero
learners or classify completed dates alone as recording-ready.

The local cover acceptance server privately calls the exact standalone Source
cover selector/signer with a verified read-only database connection and existing
AWS identity. This is a test harness, excluded from the application release. The
real destination integration calls the new Source cover endpoint after release.

## Validation

- 41 isolated checks passed on the clean PR45 + explicit admin-file stage: admin
  review, scoped sales, workspace entry and typed API contracts. The additional
  duplicate activity-offer regression passed after correcting its synthetic
  readiness fixture: 42 distinct destination checks in total.
- 21 hermetic Source tests passed. Real Source cover selection used two SELECTs
  inside READ ONLY and retrieved the original S3 image successfully, without
  starting the Source application or storing a signed URL.
- Real browser acceptance passed: actual source cover, full-page course, video
  embed/document grants, quiz questions and stateless grading, display/pricing,
  local draft save/publication/hiding, desktop/mobile/dark, no overflow, exceptions
  or API 5xx. Publication tests wrote only to the isolated local database.
  This verifies preview rendering/grading, not playback availability at every
  external provider. No learner journey or real payment was executed.
- Clean-stage TypeScript/production build, frontend lint, destination Ruff lint/
  format and migration drift passed. Existing Source live.py reports four baseline
  lint findings under the destination Ruff configuration; new Source modules are
  checked separately. Source aggregation has not had deployed HTTP acceptance.
- The historic whole suite remains non-green (683 tests, 10 failures, 73 errors,
  one skip). Its existing required-progress fixture failure was reproduced on the
  exact clean PR45 baseline; no learner completion semantics were altered here.

## Publication boundary

Publish only the explicit admin delta from current merged main, preserving unrelated
local WIP, env files, paused Bunny work, branch state and all Source day/night refs.
Review/deploy Source first, verify read-only aggregate/cover HTTP responses, then
review/deploy destination and refresh metadata. No new migrations are expected.
Do not deploy the private local harness, signed grants, profiles, logs or tmp files.

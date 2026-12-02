# Source activity reflection and review

Source PR905 is merged and deployed at `fc73002aa6fd54f22748eac0eb91d6c85f236136`. CI/CD46788741777, including deployment, calendar/freshness gates, service health and five-minute monitoring, passed. The separate video-worker monitor46790967696 passed. Destination rollout is pending.

Source authored activities frequently require reflection or tutor/coach review. The destination implements the seven-step source form:100-word learning reflection, actual programme/component KSB choices with before/after confidence, workplace application or support, owned private evidence with consent, employer benefit, self-reported time/date/declarations, and review. The source export queries curriculum only; it creates no source student, submission, file, attendance or calendar. All local work uses the existing RLS-protected submissions/revisions/file tables; no new migration is needed.

The pure reflection policy carries an AST hash and the actual Source ReflectionWindow readiness-block fingerprint. Eleven fixtures run through both that actual current-main TypeScript block and the port with matching checks. Source CI reads the same form through its existing `/test-frontend` mount. Native outlines advertise the shared engine once, avoiding a publication request for every activity. A programme with no actual KSBs stays empty and follows the source's no-selection-required rule; no codes are fabricated.

Students can save versioned drafts, submit, see feedback and revise returned/partial work. Submitted and accepted reflections are read-only. Unlike monthly assignments, partial activity reflections require revision. Staff review exposes only files actually referenced in the saved submission. The saved activity prompt is evidence context for that student's work, not a second curriculum database.

Tutor acceptance and activity proof remain separate. Readings/slides can complete after accepted work; quiz completion additionally requires an owned passed attempt, and required video/audio playback additionally requires measured watch coverage. Recorded sessions require the existing scoped unique recording coverage plus the reflection decision. Live replay never creates attendance. A source outage does not undo a saved tutor decision; completion reconciles when the learner returns after Source recovers. Historical descriptor/attempt behaviour remains compatible.

Validation:

- [Actual deployed Source reads](validation-reflection-source-20261202.json), [independent READ ONLY SQL](validation-reflection-sql-20261202.json) and [actual Source form parity](validation-reflection-parity-20261202.json).
- [Actual browser acceptance](validation-reflection-browser-20261202.json): real source reading/KSBs, real private evidence upload, draft/submit/review/feedback, completion after review, another learner404, desktop/mobile/dark, no overflow/exceptions/API5xx. The journey uses an explicit local test grant, not a public sale.
- 38 historical-mirror/owned-reflection/API/query tests pass. The delivery/work/current-checkout regression ran49 tests;48 passed and one older recording fixture lacked its now-required activity type. That fixture and the positive playback/quiz proof checks pass in the targeted rerun. Source61 hermetic tests, frontend types/lint/build pass. The earlier whole-suite baseline remains documented in HANDOFF.

All synthetic users and learner writes remain in isolated local Postgres. The unique reflection test blobs were removed. Self-reported hours and declarations do not award official OTJ credit, attendance or certificates. Verified attendance, official apprenticeship OTJ/certification and partial-stage/lecture/token mappings remain separate work.

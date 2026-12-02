# Bunny-qualified LMS admin improvements

Deployment was subsequently requested. The prerequisites below were completed on
Hostinger, but PR47 remains pending real CI during the GitHub Actions outage; new
application code is not deployed. See the [deployment receipt](BUNNY-ADMIN-DEPLOYMENT-20261202.json).
The subsequent [media audit](BUNNY-ADMIN-MEDIA-AUDIT-20261202.json) supersedes earlier
sample-only coverage: selected document input now supports actual103MiB originals,
and protected conversion is also wired into the real learner.53 focused tests pass.
Known28 incomplete exported references still need Source resolution; readiness now
blocks those references. The checklist below records implementation, not an assertion
that every external provider file works or that the new learner demo is complete.

Current task is local implementation first. Preserve deployed Hostinger site and all
unrelated WIP. LMS code/data and Bunny content are read-only; no source uploads, collection
creation/deletion, meeting joins, messages or Source changes. The user separately approved
adding only the LearnHub/local playback domains in Bunny; see verification below. Any removal here affects
only our listing/overrides; historical paid access and evidence remain.

- [x] Verify exact Source-module collection markers against real Bunny libraries.
      Eligible means a verified Source collection with actual videos; empty folders
      and legacy WordPress/Drive-only courses do not qualify. Keep all content types
      inside an eligible course, including reading/PDF/PPT/quiz/live resources.
- [x] Limit source catalogue/facets to that verified set. Clean blank/placeholder
      programme/cohort/group options without renaming legitimate Source records.
- [x] Replace learner-statistics switch with All courses / Upcoming live /
      Live & recorded / Recorded. Use verified start/end/teaching/recording facts;
      provide an explicit unclassified state when facts are incomplete.
- [x] Course list reads metadata only, paginates and never loads course contents.
      Course opens week headers; opening a week fetches activity summaries;
      selecting an activity fetches its body/quiz; selecting a resource grants it.
      Cache/invalidate exact reads; do not load all files, quizzes or players.
- [x] Complete actual typed previews for Bunny video, PDF, PowerPoint, audio,
      reading, quiz, assignment and live content, with readable formatting.
- [x] Expand destination-only component editing with rename, hide/show, local
      removal/restore and type-aware editable content/settings. Preserve Source
      definitions and protected/frozen rules; retain paid history.
- [x] Assign existing instructor/tutor accounts using real CourseInstructor
      relationships and existing permission system. Prepare visible public name,
      biography/avatar/profile link; no guessed account from a lecturer string.
- [x] Return and display existing Source Teams join links and full relevant live
      session/component data, authenticated and scoped. Viewing never joins a
      meeting, books, changes attendance or writes back to Source.
- [x] Retain simple course-level caption/image/category/home/price/delivery/offer
      controls and explicit draft/publication. Do not auto-publish imported courses.
- [x] Verify isolated backend/browser/requests/permissions/formatting, then record
      completed items and exact release scope. No broad commit or unrelated WIP.

The existing single-command Hostinger updater remains unchanged:
`bash /root/deploy-learnhub.sh`. No deployment or new Source API change is implied by
this implementation checklist. Learner preview belongs to this admin task; broader
learner purchase flow remains a later review. The newly requested demo Start/Submit
workflow and running activity/quiz timers are deferred to the next step, as requested;
existing stateless checking is not that completed demo.


Verification on 2 December 2026:
- 483 actual Bunny collections checked against exact Source module markers; 24
  eligible courses. The current Source teaching dates put all 24 in Live & recorded;
  Upcoming live and Recorded currently have no qualifying courses. No dates invented.
- 50 focused backend tests pass, including typed endpoints, document limits, local
  edits/freeze/permissions and hidden/removed readiness. The PDF same-origin frame
  header also passed its targeted regression. An 88-test broader run passes 87 and retains the previously
  reproduced progress-fixture failure (0 versus expected 50). No completion policy
  was changed to conceal that older failure.
- Types generated from an isolated clean release, production frontend build, targeted
  lint/format, API contract/query budgets and migration drift checks completed.
  Lint retains existing React warnings. No new migrations or dependency files.
- Real Source grants returned Word, PPT, MP3 and PDF with HTTP 206/content types;
  a 20-question Source quiz, 14 scoped Teams links and an actual Bunny recording
  were read. The destination Bunny signer was verified against that Source recording.
  No quiz attempt, meeting join, Source/Bunny content write, purchase or file upload occurred.
- Catalogue/cards, initially closed weeks and an opened week's activity list were
  inspected visually. Summary was 5,023 bytes for a 1,073-activity course. The
  selected component alone then requested its body and one file grant.
- Isolated Edge acceptance passed 13 browser checks with actual Source data: lazy
  requests, quiz checking, PDF/Word/PPT/audio, local rename/hide/show/remove/restore,
  caption/tutor draft save, prices, discard, mobile/dark and no application errors,
  API 5xx or page overflow in the final run. All private acceptance drafts were discarded.
- Fixed a real Office Online failure: selected Word/PPT files are converted to a
  protected same-origin PDF, with bounded downloads, isolated conversion, short cache,
  staff authorisation and byte ranges. Actual PPT became a 23-page, 967,149-byte PDF;
  Word became a 240,547-byte PDF. Source files/formatting remain the input; no curriculum
  mirror or Source upload. Existing Windows Office supplied local conversion.
- Fixed real Bunny 403 playback, which Bunny returned inside HTTP 200: both libraries
  originally allowed only lms.kentbusinesscollege.org and dev-lms.kentbusinesscollege.net.
  After explicit user approval, added exactly learnhub.abcsolutions.ai, localhost and
  127.0.0.1 to libraries 798153 and 796471. Existing domains and protections retained.
  Real players accept all five origins. No-referrer blocking remains; LiveSessions
  rejects an invalid token. Curriculum's pre-existing token-disabled state was retained.
  Actual selected recording iframe loads its video element, with no meeting join.
- Earlier browser runs exposed test-selector issues, a transient Source 503 and local
  development-server connection exhaustion. Corrected the harness selectors and disabled
  persistent connections only in the isolated 8018 launcher; normal 5173/8000 untouched.
  The final complete run passed. These earlier failures are retained in private logs.

This NEW Bunny/lazy-loading/editing change is LOCAL ONLY. Production remains the
previously deployed bf938956 release. Existing normal localhost:5173 is unchanged;
this isolated preview is http://localhost:5187/console/courses?tab=lms-content.
The preview backend is 8018 using local workspace_review, with actual read-only Source
APIs; no private cover monkeypatch. No local branch switch, commit/push/PR or deployment.

An eventual deployment needs the four selected Bunny library API/token environment
references on the existing server and a complete verified qualification refresh BEFORE
serving the filtered catalogue. The existing Linux Hostinger server has no Office converter;
inline Word/PPT preview requires an approved LibreOffice installation before deployment.
No package was installed there and no server source/config was changed for this task.
Never ship an unseeded zero-proof rollout. The updater
remains the existing one-command Hostinger update. Do not auto-publish any listings.

Exact local release receipt: [BUNNY-ADMIN-LOCAL-20261202.json](BUNNY-ADMIN-LOCAL-20261202.json).

## Repair verification superseding deferred items above

- [x] All28 original legacy file identities and typed grants:22 storage,6 exact
  public originals. Source adapter PR934; no Source data/storage mutations.
- [x] Both truncated PDFs: complete byte-verified originals; all10+26 pages parse
  and render. No guessed substitute, partial reconstruction or file replacement.
- [x] Distinct learner demo Start/Submit/result/retake and Source time-limit expiry.
- [x] Activity start/pause/finish and actual audio/Bunny playback timers.
- [x]88 destination regressions,68 hermetic shared Source tests,13 admin browser
  checks,5 demo checks and2 real playback checks. The old progress fixture now
  declares its intended Required activities; production completion rules unchanged.
- [ ] Paired exact CI/review, Source main release/read acceptance, new Linux
  candidate preflight, Hostinger update and live browser acceptance.

Earlier50/53-test receipts and deferred-demo/missing-original notes are historical.
Do not describe this list as deployed until the unchecked release gate is observed.

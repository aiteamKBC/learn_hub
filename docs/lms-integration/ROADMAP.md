# Authoritative LMS integration: current status


Latest observed Source release: PR934 /942a984c, CI/CD46950900358 completed
successfully, including monitoring. Actual HTTPS acceptance passed all28 repaired
legacy grants and both complete PDF originals. LearnHub's final preview selection
refresh fix and clear freeze label are included in the updated PR47 candidate.
Its exact new CI/Linux checks and Hostinger update remain required.

Content uploads and edits remain in the LMS database and existing storage. LearnHub reads the complete authorised catalogue, current curriculum, files, quizzes and recordings on demand. Its own database stores editable catalogue mappings, presentation, prices, purchases, learner work, progress and results. It does not persist a second curriculum or create Source learner tables/accounts. See [content agreement](AUTHORITATIVE-CONTENT.md).

## Catalogue and administration

The last verified deployed release is destination PR46 `bf938956`; its recorded Source release is PR928 `0951c9a2` ([production receipt](ADMIN-REVIEW-PRODUCTION-20261202.json)). The previous 399-reference catalogue remains discovery metadata. The user's newer requirement restricts administration/new sales to courses verified against nonempty Bunny collections: 483 collections were checked, qualifying 24 courses. This newer change is in PR47 and is not yet deployed. Earlier GitHub delays have begun clearing; the repaired candidate needs its own exact checks. Initial F-drive matches remain editable suggestions; no dates or programme/group relationships are invented.

The new catalogue reads metadata only, then week headers, selected-week activity summaries, selected activity and selected file. It supports All courses / Upcoming live / Live & recorded / Recorded and real programme/cohort/group/tutor filters. The 24 currently qualifying courses are Live & recorded according to Source dates; empty categories are valid. Presentation, pricing, instructor assignment, local component edits/protection and learner rights remain local. No curriculum clone or new Source tables.

The complete media audit found 6065 references and 4476 distinct resources. All 3125 distinct Source S3 objects passed bounded range reads without 403/404; this is not a full-rendering claim. All 13 real PPTX files above the old 40MiB limit converted on Hostinger after raising selected-input capacity to 128MiB, retaining archive/output limits. Actual local learner Word/PPT previews and ownership/revocation/cache/range checks pass. The28 incomplete WordPress/Office identities now resolve through Source PR934's read-only adapter:22 existing storage originals and six exact public attachment originals. No Source content/database/storage mutation was needed. See [media audit](BUNNY-ADMIN-MEDIA-AUDIT-20261202.json).

Open `/console/courses?tab=lms-content`. Choose a Source material, adjust its Course/Programme/Category, presentation, delivery, price/free choice, access duration and home-page placement, then publish. Hide/archive, remap and reorder remain available. All production Source listings are initially hidden until the administrator chooses their actual commercial presentation and price; acceptance never invents public production prices.

## Implementation and evidence

| Kit | Implemented behaviour | Evidence |
| --- | --- | --- |
|00-01|Complete read-only Source contract; native/legacy content and protected existing storage|[Source contract](kits/KIT-01.md)|
|02-03|Metadata-only descriptors, editable initial mapping, pricing/publication/home, pinned purchase rights|[Catalogue](kits/KIT-02.md), [admin](kits/KIT-03.md)|
|04|My learning, Source activities/PDF/video, eight native quiz types and legacy engines, local history|[Actual full learner journey](validation-authoritative-20261202.json)|
|05|Scoped Live/Mix/Recorded delivery, ready recordings/resume, bounded watch coverage, audited date amendments|[Delivery deployment](DELIVERY-PRODUCTION-20261202.json)|
|06a|Monthly assignments, actual Source topics/KSBs/rules, private evidence, local coaching, staff assessment|[Work release](WORK-RELEASE-20261202.md)|
|06b|Seven-check Source reflection, benefits/KSBs, private evidence, staff feedback/revisions|[Reflection release](REFLECTION-RELEASE-20261202.md)|
|06c|Explicit local staff attendance, corrections/history and stale-schedule guards|[Attendance release](ATTENDANCE-RELEASE-20261202.md)|
|06d|Required-only progress/time reporting and destination completion certificate/PDF/public verification|[Achievement release](ACHIEVEMENT-RELEASE-20261202.md)|
|07|Explicit activity/stage selection, token pricing/confirmation, receipt-pinned partial/full upgrades and retained history|[Scoped sales release](SCOPED-SALES-RELEASE-20261202.md)|

The table records the implemented integration kits and their historical acceptance, through catalog0016, commerce0015 and learning0014. [Scoped-sales production receipt](SCOPED-SALES-PRODUCTION-20261202.json), [schema receipt](SCOPED-SALES-SCHEMA-20261202.json) and [93 focused tests](validation-scoped-sales-tests-20261202.json) belong to that earlier release. They do not prove completion of the newer Bunny/admin/media requirements. The repaired release passes88 destination feature/shared tests and68 hermetic
Source reader/shared tests. The distinct learner demo now has Start/Submit/results,
Source quiz expiry with one automatic submission, response demos, and running
reading/audio/Bunny timers. Real playback and admin browser checks pass without
learner-history or token writes. Source PR934 and LearnHub PR47 still require their
reviewed, checked merged-main releases and observed production acceptance.

All487 Office packages satisfy the converter's directory, format, encryption,
macro and expansion guards.1271 of1273 original PDFs had normal endings; the two
truncated originals now resolve at read time to complete existing originals.
Every damaged byte matches the full original prefix; both full hashes are pinned.
All10 Chapter05 pages and26 presentation pages parse and render nonblank. No
Source file is replaced, and no partial reconstruction is represented as complete.

Native fixed-instalment provider collection remains a separate unfinished capability.

## Verification and operating limits

Actual Source acceptance covers admin publication/home/free checkout, My learning, PDF and a10-question100% quiz; recording playback; private assignment/reflection evidence and staff decisions; attendance correction; certificate PDF/verification; and selected-content wallet purchases with exact debit and locked unpaid activities. Browser journeys run only with synthetic accounts in isolated local Postgres, including mobile/dark and other-user404 checks. Production/source receive no synthetic learners, payments or attempts.

Focused release tests and clean release checks are recorded with each receipt. The historic whole-project suite remains a separate failing baseline (683 tests,10 failures,73 errors,1 skip); focused passes are not described as a green whole suite.

Destination certificates certify its own completed Required activities. Official apprenticeship OTJ/qualification awards and Source student results are not fabricated or imported. Live attendance is explicit local staff verification; replay is not attendance. Source fixed-instalment mapping consumes the existing verified payment ledger; browser acceptance settles synthetic local callbacks and collects no real funds. Existing native fixed-instalment provider collection remains pending. The Source token offer flow is usable without enabling the unfinished generic native lecture-token endpoint.

Keep runtime lms_app, owner-only schema changes, Source read-only, and both current source day/night references and autoscaling/business settings intact. The Source service bearer expires8 December2026 at19:03 Cairo; rotate its pinned references on both source services and destination together. No secrets or signed media links belong in these records.

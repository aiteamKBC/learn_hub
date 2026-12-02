# Authoritative LMS integration: current status

Content uploads and edits remain in the LMS database and existing storage. LearnHub reads the complete authorised catalogue, current curriculum, files, quizzes and recordings on demand. Its own database stores editable catalogue mappings, presentation, prices, purchases, learner work, progress and results. It does not persist a second curriculum or create Source learner tables/accounts. See [content agreement](AUTHORITATIVE-CONTENT.md).

## Catalogue and administration

399 Source references are discoverable;272 active materials have initial editable course/category mappings and236 programme memberships. Initial F-drive/Evidrise identity matches are suggestions. Metadata refresh runs every300 seconds; on-demand content uses a temporary30-second cache. Staff edits, paid identities and historical attempts survive refresh. Source removals stop new sales without deleting history.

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

Source main/deployed is `fc73002aa6fd54f22748eac0eb91d6c85f236136` (PR905). Destination PR43/main `3be7ba4c240c27024749e5ccdfbff273dcde1b75` is deployed, through catalog0016, commerce0015 and learning0014. All listed Source-integration kits have implementation and acceptance evidence. [Production receipt](SCOPED-SALES-PRODUCTION-20261202.json), [schema receipt](SCOPED-SALES-SCHEMA-20261202.json), [93 focused tests](validation-scoped-sales-tests-20261202.json). Source is unchanged by scoped sales.

## Verification and operating limits

Actual Source acceptance covers admin publication/home/free checkout, My learning, PDF and a10-question100% quiz; recording playback; private assignment/reflection evidence and staff decisions; attendance correction; certificate PDF/verification; and selected-content wallet purchases with exact debit and locked unpaid activities. Browser journeys run only with synthetic accounts in isolated local Postgres, including mobile/dark and other-user404 checks. Production/source receive no synthetic learners, payments or attempts.

Focused release tests and clean release checks are recorded with each receipt. The historic whole-project suite remains a separate failing baseline (683 tests,10 failures,73 errors,1 skip); focused passes are not described as a green whole suite.

Destination certificates certify its own completed Required activities. Official apprenticeship OTJ/qualification awards and Source student results are not fabricated or imported. Live attendance is explicit local staff verification; replay is not attendance. Source fixed-instalment mapping consumes the existing verified payment ledger; browser acceptance settles synthetic local callbacks and collects no real funds. Existing native fixed-instalment provider collection remains pending. The Source token offer flow is usable without enabling the unfinished generic native lecture-token endpoint.

Keep runtime lms_app, owner-only schema changes, Source read-only, and both current source day/night references and autoscaling/business settings intact. The Source service bearer expires8 December2026 at19:03 Cairo; rotate its pinned references on both source services and destination together. No secrets or signed media links belong in these records.

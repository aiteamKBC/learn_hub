# Authoritative LMS content — current requirement

Confirmed by the user on 1 December 2026. This supersedes the older mirror/pilot/manual-only notes in this folder.

The LMS database is the one source for curriculum uploads, weeks, activities, quiz definitions and media references. Evidrise reads that content on demand through an authenticated GET-only adapter. No LMS model, table, migration, learner account, progress record, attendance record or submission is created by this integration.

Evidrise stores its catalogue references, presentation, prices, programme/category relationships, visibility and learner entitlements. Learner progress, results and an immutable question definition for an individual attempt are local learner history. A short shared request cache is transient; it is not a second persisted curriculum.

All source modules are discoverable, including explicit removed/archived status. Initial catalogue mappings use stable source identities and clear catalogue/Evidrise reference matches. Missing products/programmes are hidden metadata listings for actual source curricula. No fictional reference course is inserted as learning content. Manual changes and unlinking take precedence over later catalogue synchronisation.

Staff can select the catalogue course, programme, category, delivery, display details, price, home-page placement and order. Publication checks the current source and creates only a local commercial release reference, with no copied lessons. Existing purchase fulfilment grants the matching local source right idempotently. Source changes are read on the next uncached content request. An attempt already in progress retains its own question definition.

Source PRs 897 and 899 are merged and deployed at `9b21552849e3b2bd499e8230d6bc92063af4e114`; CI 46753754717 passed. Both the day and night service definitions preserve their existing configuration and carry the explicit all-modules scope flag. Deployed HTTPS acceptance returned 399 records, including 272 active records and 36 legacy courses. Repeat discovery transferred 248 bytes. The real source PDF returned 206 with a valid PDF signature; anonymous and invalid-token reads returned 401 and writes returned 403. All 41 hermetic source tests passed. No source business database writes were made.

The v2 player supports native and legacy quiz engines, source-bound private images, reading, PDF/Office, native audio/video, YouTube and supported provider embeds. Missing authored grading definitions or evidence/review/live workflows remain explicit readiness failures. Do not describe Live/Mix, evidence, partial purchases or certificates as accepted until their workflow and tests actually pass.

Payment orders reserve the source identity and access terms before taking payment. A later staff remapping or hide cannot silently replace the curriculum purchased. Manual catalogue refresh is coalesced in a background job; scheduled metadata discovery remains every five minutes. Editing local display details remains available during a temporary source outage. Individual activity bodies are fetched only when opened.

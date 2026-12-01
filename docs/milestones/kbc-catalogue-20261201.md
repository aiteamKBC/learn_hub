# KBC catalogue, programmes and independent courses

## Agreed decisions

- Work in `E:\learn_hub` on `khaled-ashraf-changes`; preserve changes and do not touch LMS_v2.
- Use actual public metadata from https://kentbusinesscollege.com, never demo content.
- KBC will be the visible catalogue. Review the existing items before any archival;
  retain existing courses, learner access and history. No old-data mutation is authorised
  until the concrete archival list has been reviewed.
- New entries are visible for browsing only. Payments and learning remain unavailable
  until actual lessons and deliberate prices are prepared in the next phase.
- English names/captions are retained; arrange source descriptions for our presentation.
- PCP remains one programme containing Operational, Strategic and Chartered pathways.
- Marketing Impact & Planning (Level 4) and Marketing Strategy are different courses.
- Marketing Technology Executive and Marketing Technology are the SAME course;
  preserve the programme-specific module name. The user chose to retain Social Media
  Executive and Social Media Management separately for now, with editable relationships.
- The user approved archiving the EXACT reviewed 17 public course IDs and six category
  IDs in `tmp/kbc-catalogue-20261201/existing-catalogue-review.json`, AFTER KBC is ready.
  Preserve enrolments, content and history; do not archive LMS recording drafts.
- Updated artwork decision: generate book-style covers for the three categories and
  seven programmes now, branded **Evidrise** (capital E, other letters lowercase).
  The user approved the photographic/typographic samples and rejected the initial
  ceramic still-life direction. Individual course artwork waits for Bunny/live linking;
  information modules inherit a related programme/category cover temporarily.
- Real named modules without a standalone page become independent information-only
  courses derived from their programme source; no invented curriculum or recordings.
- Kent Business College is the programme provider. Preserve the LearnHub project and
  workspace implementation; the user corrected the cover brand to Evidrise.
- Generate original raster artwork using ImageGen, using our warm ivory/orange/charcoal
  identity and the actual subject description. All covers can be changed in the console.
- Categories, programmes and course metadata/captions/images/relationships are editable
  from the console. Re-import must preserve these edits.
- No video/LMS/Bunny migration or playback activation in this phase.

## Source inventory

Public index review on 1 December 2026 found three colleges, seven programme cards and
28 short-course catalogue entries. Some extended courses are also programmes. A local
read-only snapshot contains 38 distinct detail pages, their source URLs and checksums
at `tmp/kbc-catalogue-20261201/source-snapshot.json`. Counts are source-card counts,
not yet final imported course counts. PCP detail accordions are pathways, not courses.

## Implementation and validation

Keep import idempotent and separate from schema migrations. Use local isolated Postgres
for all tests. Schema changes must be additive, with a reviewed owner-only migration
before the normal guarded deployment. Do not run tests or seeds on the shared DB.
The real-content import requires an explicit target fingerprint, an existing staff
actor and a dry-run report. It must not overwrite prior entries or source edits.

Public pages: home areas/programmes/courses, category detail, programme list/detail,
independent course detail and category/programme filters. No zero-lesson sale, invented
prices, recording availability or promised award from completing a single module.

Console: programmes CRUD and ordered links/pathways, course metadata and information
listing controls, category image/description, safe public-cover upload and preview.
Verify staff permissions, private-course isolation, draft visibility, blocked checkout,
source deduplication/edit preservation, cache updates and mobile layouts.

## Progress

- Source collection completed; module mappings under review.
- All six discovery answers above received.
- Public source metadata is normalised into three categories, seven programmes and
  37 courses/modules, with 32 programme-course links. No lesson/video data was imported.
- Catalogue models, APIs, importer and public/console pages have been started.
  All 39 focused archive/catalogue/console/API/RLS/query-budget tests passed locally.
  Frontend build and lint passed; final visual/source/import validation is outstanding.
  Migration 0013 is applied to isolated local runtime/TEST databases only.
- Ten approved book-style covers are complete, branded Evidrise, visually reviewed
  and packaged as 2.10 MB total WebP (largest under 300 KB). Earlier originals remain
  preserved in output. Selected paths: `tmp/kbc-catalogue-20261201/book-cover-images.json`.
  Production prompt recipes: `backend/apps/catalog/data/cover-prompts.json`;
  reusable next-phase template: `docs/design/evidrise-course-covers.md`.
- The complete real bundle was imported into the isolated local runtime: all 37 course
  details, seven programmes, three category pages and ten cover responses passed.
  Console caption/course/category edits reflected immediately on public detail pages,
  then were restored. All old course fields and enrolment counts remained unchanged.
- Source preparation script `tmp/kbc-catalogue-20261201/prepare_manifest.py` writes the
  real source dataset `backend/apps/catalog/data/kbc_catalogue.json` and image specs.
  Re-run after mapping answers; keep generated image keys stable.

### Remaining before completion

- Exact source mappings, ten selected covers and complete local import are reviewed.
- Review pagination, mobile layouts and remaining code concerns, update build-status.
- Final lint/format/migration/schema/build/tests, commit, push existing branch, PR/main CI.
- Apply reviewed additive migration 0013 through the verified server owner connection;
  run the standard guarded deployment; targeted real-data import and KBC activation.
- Only AFTER ready, archive the approved 17 old courses and six old categories by exact
  IDs from the private review JSON, with their data/enrolments retained. Verify counts,
  access, metadata, image responses and nine workspace roles; preserve deployed backups.

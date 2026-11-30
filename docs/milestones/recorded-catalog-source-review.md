# Recorded catalogue: source review

LearnHub can now prepare real recorded-course listings from the LMS/Bunny inventory.
Each source edition creates a hidden platform-course draft. Staff review the lecturer,
recording year and image in **Console → Courses → LMS recordings**, then prepare
the lessons and price through the existing course builder and publication controls.
Importing an edition never publishes it or grants access to a recording.

```mermaid
flowchart LR
    A[LMS and Bunny read-only inventory] --> B[Private review folder]
    B --> C[Hidden LearnHub course drafts]
    C --> D[Staff review of each edition]
    D --> E[Select recording lessons and configure prices]
    E --> F[Existing publication controls]
    F --> G[Home and public course page]
```

## Scope

- Editions stay separate, grouped by course and ordered by lecturer/year in the console.
  Collection references remain available to staff; importing does not move videos.
- Lecturer presentation is separate from authentication. Import does not create teacher
  accounts or display the importing administrator as the lecturer.
- A suggested module-start year is never a confirmed recording year. Staff can leave
  the recording year unknown. Only the approved year appears publicly.
- Real images are bounded JPEG/PNG/WebP assets in the catalogue database. A portrait
  must match the full lecturer name after normalising titles and whitespace. A change
  to a different lecturer removes the previous portrait.
- Review the cover for public use. Video frames can contain attendee details; use the
  existing **Edit course details → Thumbnail URL** override to select a public cover.
- Import has no payment, mail, Microsoft/Teams, storage-upload or video-playback side
  effects. No source credentials or signed playback links are imported or sent to clients.
- A library of live-session recordings supplies **recorded** listings. It does not
  create upcoming live availability. LMS timetable integration is a later phase.

## Import

The private folder contains `recorded-review.json`, `image-manifest.json` and local
image files. The command whitelists marketing metadata; it ignores playback URLs and
video lists. Keep the folder out of Git, including original thumbnails and portraits.

Validate the folder and inspect the target database fingerprint:

```powershell
python manage.py import_lms_recordings --review-dir "<private-review-folder>"
```

This is a dry run. Applying requires the exact target fingerprint and an existing,
active staff account UUID:

```powershell
python manage.py import_lms_recordings --review-dir "<private-review-folder>" --apply --expected-database "<verified-fingerprint>" --actor-id "<staff-uuid>"
```

Apply `catalog.0010_recordingsource` through the verified owner migration connection
before importing. Repeating an import skips known source keys and preserves staff
edits, prices, existing course slugs and publication state. It is not a continuous
synchronisation job and does not overwrite an edited listing with source data.

## Review and publication

1. Open `/console/courses?tab=recordings`; search by course, lecturer or confirmed year.
2. Review an edition's source references, counts, cover and lecturer. File counts can
   include duplicate recordings and do not prove curriculum completeness.
3. Save the confirmed lecturer/year, or save pending review. This changes no publication
   state. A published course must be unpublished before changing recording identity.
4. Use **Open course builder** to select actual lessons and add the course overview.
   Use **Pricing and publication** for existing catalogue controls. Imported courses
   start outside subscriptions and business plans; their inclusion is deliberate.
5. Publication requires source review, an overview and recording lessons, in addition
   to the existing video-readiness and pricing checklist. Duplicates retain their source
   provenance and require a new review.

Public images and metadata follow the same published-course gate. Console image URLs
are staff-only and are never stored as the editable thumbnail override. Public cards,
lecturer portraits, recording years and recorded-course filters use approved source
data. Console changes invalidate both source-review and public-catalogue client caches.

## Verification and limits

Implementation checks use an isolated local Postgres 18 database. The real app role
has RLS enforced, and external integration credentials are disabled. A private import preview contains 38 real
draft editions, 38 thumbnails and 21 matched lecturer portraits; eight editions have
source descriptions. No real edition was approved or published during verification.

The browser check covers all 38 editions through pagination, PMP's two editions,
search, image loading, a pending save, public exclusion, and phone light/dark layouts.
The new tests cover source review, authorisation, image privacy, re-import preservation,
publication gates, lecturer search and source provenance through duplication.
The final focused run passed 31 tests, including API contracts, RLS and query budgets.
Backend lint/format, frontend lint/build and the migration consistency check passed.

The broader catalogue regression run also exposed eight existing failures, reproduced
from the untouched `bc36163` backend using a read-only Git archive (no branch/worktree
switch). They concern the old organisation-course publication expectation, a discovery
fixture that violates `ck_price_free_xor_tier`, five token-column fixtures with incomplete
pricing, and the old personal-plan access expectation. They are outside this change;
the complete database regression suite is therefore not green.

Personal token unlocks, live scheduling, checkout, B2B intake workflows and video
entitlements retain their existing behaviour. This phase does not claim a completed
booking-to-playback scenario or enable the currently gated personal-token unlock path.

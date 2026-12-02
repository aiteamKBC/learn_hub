# Reviewed public KBC catalogue

`kbc_catalogue.json` contains public English metadata collected on 1 December 2026
from https://kentbusinesscollege.com: three colleges, seven programmes, 37 independent
course/module information entries and 32 programme-to-course relationships. Each row
retains its public source URL and source-page checksum. Source index cards comprised
seven programmes and 28 short courses; additional named modules come from the actual
programme curriculum. There are no invented lessons, lecturers, prices or availability.

Marketing Technology Executive links to Marketing Technology. Marketing Impact &
Planning and Marketing Strategy remain distinct. Social Media Executive and Social
Media Management remain distinct pending the actual content inventory. PCP remains
one programme with Operational, Strategic and Chartered pathways and shared courses.

The ten original Evidrise covers were generated with built-in ImageGen. `kbc_images.json`
records the packaged WebP hashes and dimensions; `cover-prompts.json` retains their
recipes. Individual course artwork is deferred to the Bunny/live linking phase. The
current information listings inherit a related programme or category cover.

Run `python manage.py import_kbc_catalogue` for a read-only preview. Apply needs the
reported database fingerprint and an active existing platform staff UUID, plus explicit
`--publish-information --activate-kbc` for the reviewed browsing-only rollout. Run schema
migrations through the owner connection first. The app/import always runs as lms_app.

Import is atomic and idempotent. Existing source rows and admin edits are skipped,
including publication choices and images. It never archives old content, changes old
prices, publishes a learning version, grants enrolment, connects video or sends mail.
Archive the separately approved old IDs only after verifying the new catalogue.

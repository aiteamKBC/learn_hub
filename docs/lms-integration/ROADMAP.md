# LMS integration â€” current plan and evidence

## Agreed architecture

All content uploads and edits remain in LMS. Evidrise reads its catalogue, curriculum, quizzes, files and session recordings on demand. Evidrise stores editable initial catalogue mappings, display/pricing, local learner rights, notes, progress and attempts. There is no second persisted curriculum database. See [AUTHORITATIVE-CONTENT](AUTHORITATIVE-CONTENT.md).

## Completed and deployed foundation

Destination PR37 / main `b2adc0929e1c3ab8be1869a5e825c49d9291b687` is deployed and enabled locally/on the server.399 metadata references,272 active mapped materials,236 programme memberships and272 category links were verified. All source listings were initially hidden pending admin approval. No persisted full curriculum copies remain. Native local course authoring is preserved separately.

Admin discovery/editable mapping, price/free choice, publication/hide/archive, featured-home placement, paid identity binding, My learning and authoritative native/legacy content reads are implemented. Automatic metadata refresh runs every300 seconds; content has a temporary30-second cache. Manual edits and historical attempts survive source refresh/outages. Initial F-drive/Evidrise references are metadata suggestions, not invented learning material.

The actual local browser journey passes admin pricing/publication, featured home, free checkout, My learning, a source PDF and a10-question native quiz scoring100%, with another learner rejected404. Desktop/mobile/dark screenshots were reviewed; no overflow/exceptions/API5xx. [Foundation acceptance](validation-authoritative-20261202.json).

## Delivery release

Source PRs902/903 are merged and deployed at `eef99f6f3884ba1cdbed60951b327760d8482118`; CI/CD46771896067 passed.49 hermetic source tests pass. Actual HTTPS acceptance reads source schedules and obtains scoped recording grants; S3 range206 and wrong occurrence404. [Source evidence](validation-delivery-source-20261202.json).

Destination delivery adds scoped Live/Mix/Recorded sessions, source-signed recording playback/resume, honest local watch coverage, and explicit audited same-group date amendments. Checkout pins the reviewed mode/group/dates before payment. Source group/schedule-owner changes require renewed publication review. No source learner, meeting, calendar, attendee or attendance writes are introduced.

Actual local recording playback/heartbeat and cross-user404 passed in desktop/mobile/dark, without exceptions,5xx or overflow. A Recorded right exposes no live joining. [Browser acceptance](validation-delivery-browser-20261202.json). Destination migration learning0010 adds only one duration field; production deployment/application evidence is recorded in HANDOFF after rollout.

## Remaining work

Monthly assignment submission, local coaching and staff review are deployed in PR39/main24b053ca with learning0011 applied and final production/local acceptance. See [work release](WORK-RELEASE-20261202.md). Generic activity reflection/evidence/review is deployed in PR40/main04947930, with real browser and production/local/source/storage acceptance; see [reflection release](REFLECTION-RELEASE-20261202.md). Verified local live attendance is deployed in PR41/main df40adb5, with learning0012, nine learner forced-RLS tables and actual browser/production/local/source acceptance. Learning-time reporting, completion certification and explicit partial-stage/lecture/token mappings remain open. Readiness continues to block workflows whose requirements are not implemented. Do not claim every kit is closed. Whole-suite baseline failures are recorded in HANDOFF; focused passes do not replace that result.

## Operations

Source SQL is independent READ ONLY, with no source models/migrations/tables or student account intermediary. Keep day/night export references aligned and preserve current autoscaling/routing/business settings. The service bearer expires8 December2026 at19:03 Cairo. Rotation is separate from learner access expiry.

Tests use synthetic users only in separate local Postgres. No production/source synthetic learner, payment or attempt was created. Keep secrets, signed links, local profiles/logs and stopped Bunny work out of releases. Local working branches remain unchanged.


## Verified delivery deployment

Destination PR38 is merged and deployed: `8340dc42c4658fb12f0be1510840c176adbe6dab`, with green backend/frontend/secrets CI. learning0010 is applied; the affected table backup was verified and existing data signatures were unchanged. All three services are active. Production, localhost5173 and127.0.0.1:5173 return200 for root/health/readiness and401 for unauthorised learner/staff APIs. Server-to-source delivery reads38 real sessions. There are399 references,272 active mappings,236 programme links,272 category links, zero full curriculum copies and zero source learner rights in production.22 unedited hidden delivery types were refreshed; manually edited/public mappings were preserved. See [deployment receipt](DELIVERY-PRODUCTION-20261202.json).67 focused tests, clean release checks and both final browser journeys pass. No production synthetic learner/payment/attempt was created.

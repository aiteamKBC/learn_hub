# Monthly source assignments and local student work

Source PR904 is merged and deployed at `06b5c93d53f36873eeb87198894cb44dd373f6bd`; CI/CD46778898411 passed. The destination release and learning0011 are pending. This status must be replaced with the verified deployment receipt after rollout.

The source reader exposes authored assignment topics, instructions, reflection prompts, resource references and actual programme KSBs. It reads curriculum only through independent READ ONLY SQL. It does not query or write source students, submissions, calendars, meetings or attendance. One sampled source programme has no KSB definitions; its publication stays blocked until the real source data is completed. No substitute KSBs are fabricated.

The destination uses the pinned source monthly-assignment engine, topics, eight steps and thirteen checks. Students save versioned drafts, select actual KSBs, attach private project files, record dated hours, complete reflections/declarations, book actual locally published coaching, and generate/export an editable PowerPoint from their answers. Submitted work is read-only. Staff can accept, partially accept or return it for revision, with feedback and immutable revision history. Source accepted/partial progress semantics are preserved; no official OTJ credit, attendance or certificate is awarded by this release. Saved brief text is retained only as evidence context for the student's own submission, not as a second curriculum store.

Publication and checkout recheck the current source policy, authored topics, actual KSBs and available coaching. Existing rights remain readable when a listing is hidden. Coaching uses destination staff/approved instructors and destination availability; it does not create LMS or Microsoft calendar events. The actual browser work journey uses an explicit local test grant, not a public assignment sale.

Files use the destination's existing private Azure storage, independently of source S3/media grants. The browser sends an authenticated multipart upload through the destination. The server streams it to a temporary staging key, so cloud CORS rules do not control the student upload. Confirmation seals a separate private object with source-ETag and create-only conditions, checks its type/size/document format, and allows a short read grant only after ownership and rights checks. The browser receives no cloud write grant. This is format validation, not an antivirus claim.

learning0011 adds five destination-only tables: submissions, revisions, private-file metadata, published coaching slots and owned bookings. Four learner tables FORCE RLS and inherit the access/submission's learner and organisation. Slot occupancy has no learner roster. Runtime stays lms_app; only the reviewed owner migration may create these tables. No source migration exists.

Acceptance evidence:

- [Deployed source HTTPS](validation-work-source-https-20261202.json) and [independent SQL](validation-work-source-sql-20261202.json), including the exact engine hash.
- [Actual browser journey](validation-work-browser-20261202.json): admin availability, learner booking, real private evidence upload, PPTX export, submission, staff review, learner feedback, another learner404, desktop/mobile/dark, no overflow/exceptions/API5xx.
- [Actual private storage acceptance](validation-work-storage-20261202.json): final bytes survive a staging overwrite, a read grant rejects writing, and the unique probe blobs were removed. Browser evidence test blobs are removed separately after acceptance.
- Local isolated tests cover stale saves/source edits/reviews, return/revise/resubmit/partial decisions, aggregate daily hours including drafts, private-file sealing/rejection, RLS, revocation and owned bookings. Pure policy tests cover all thirteen checks, holidays/weekends/future days and missing/unowned dependencies.

All synthetic actors and database writes are confined to isolated local Postgres. No production or source test learners, submissions, payments or meetings were created. Existing whole-suite baseline failures remain documented in HANDOFF and are not described as green.

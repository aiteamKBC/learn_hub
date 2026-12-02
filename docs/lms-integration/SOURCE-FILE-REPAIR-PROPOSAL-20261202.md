# Source file reference repair proposal

Status: the user authorised fixing the narrow reader adapter, then publishing the complete repair. Implemented in Source PR934; not yet claimed deployed. Source databases, curriculum and storage files remain unchanged.

The complete eligible-course audit identified 27 WordPress attachment players and
one Office viewer whose export references omit `attachment_id` or `src`.
The exact component identifiers and original attachment identifiers were recovered
using a Source transaction explicitly set READ ONLY. These are existing course
resources, not a request to create tables, copy curriculum or change Source lessons.

The source of the lost identity is `content_export/content.py:canonical_url`: its
stable query allowlist currently preserves YouTube/Drive/Vimeo identities and
removes the required WordPress/Office file identity. `sign_asset` then returns the
incomplete external link. Adding the attachment parameter alone does not fix all
links: actual original WordPress players still return400, and the local legacy
schema API credential returns401.

Proposed narrow Source adapter change:

1. Preserve only the stable authorised WordPress attachment identifier, and unwrap
   Office's nested source identity when it points to that same trusted attachment
   service. Do not persist provider tokens, signed URLs or credentials.
2. When granting an already-authorised component asset, reuse the LMS's existing
   read-only attachment resolver and existing storage signer.22 of the28 attachment
   references have nonempty files under their exact existing migrated paths. Return
   their real file type and short-lived grant, keeping module/component association.
3. Verify the six unresolved originals using the Source's existing material service
   and actual credentials. If no original is available, return a clear missing-file
   result. Do not fabricate, replace, upload or silently remove content.
4. Adapt the destination's selected-file preview to the repaired typed grants,
   verify byte ranges and document rendering, and test other-user/revoked access.

Permission boundary: the later explicit repair-and-publish instruction authorises
the four reader/test files in Source PR934. No Source schema, curriculum, student,
storage file, credential or business setting mutation is included. The read-only
database/storage boundary remains in force. Real checks and merged-main deployment
remain required.

Separate original-file integrity findings:

- `COMP-20261019092224821D2CY10`:342890-byte PDF is truncated. Existing Source asset
  `880865d47b2ec907b5206b0f`, component `COMP-20261017103152436F1WORA`, module
  `MOD-20260915120636149383B681A6F2D5CF` is a371483-byte complete candidate. Its full
 342890-byte prefix exactly matches the damaged original. No replacement applied.
- `COMP-20260921134236909CO9ZL3`:3551232-byte PDF is truncated; no complete identical
  object or older S3 version was found in the inspected references/version history.

Both fail normal parsing and render blank/missing pages during recovery. A partial
reconstruction must not be sold as the complete original. Repairing Source files or
changing curriculum attachments is outside the requested adapter-code exception;
the original read-only boundary still applies to those data/file changes.

## Verified implementation superseding the original findings

All28 scoped grants resolve with the modified helper. The six absent migrated files
were found by their exact authorised IDs using public WP media metadata; all six
actual MP3/MP4 originals answer byte ranges. No legacy credential is changed.

Both damaged PDFs now have exact complete originals. Chapter05 uses the existing
371483-byte stored file, all10 pages verified. The Social Media presentation uses
the existing9175758-byte public original (attachment178741), all26 pages verified.
Every byte of each damaged file matches the complete original's prefix, and both
full hashes are pinned. Recovery reads and validates existing files; it never
uploads/replaces one. Later author edits bypass recovery. Public recovery is
bounded to the fixed college upload host, without redirects, with exact bytes/hash.

68 hermetic shared reader tests pass with network/database blocked. No Teams file
was edited; Teams baseline NOT REQUIRED and live Teams NOT RUN. Deployment and
observed live Source grants are the remaining release gates.

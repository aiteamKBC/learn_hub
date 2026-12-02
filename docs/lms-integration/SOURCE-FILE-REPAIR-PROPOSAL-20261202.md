# Source file reference repair proposal

Status: proposed only. Source code/database/storage have not been changed.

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

Permission boundary: the user requested Source code to be read only. Changing its
export adapter therefore requires an explicit exception for that code. No Source
schema, curriculum, student account, storage file or business setting change is
included in this proposal. Production deployment of any adapter repair needs its
own real checks and observed acceptance; this document is not that implementation.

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

# Kit 02 — local catalogue references and learner state

Curriculum remains in LMS and is read on demand. The original full-snapshot pilot is retired. `catalog.lms_content_revisions` now contains stable module descriptors only (`storage`, `module_id`), not lesson bodies, weeks, quiz banks or copied files. A bounded30-second request cache is temporary. A running learner attempt retains its own questions/answers so later source edits or outages cannot rewrite that attempt.

Destination-only tables: catalogue connections, course references, descriptors and sync runs; learner access, progress and attempts. All learner tables enforce FORCE RLS and inherit the local learner/organisation identity. There are no cross-database foreign keys or source learner writes.

The live catalogue contains399 references. Initial editable mappings cover272 active materials,236 programme memberships and272 category links. All source listings were hidden at production activation, pending admin pricing/approval. Two unused pilot curriculum copies were retired only after confirming no order, publication or learner history referred to them. Production synthetic users, purchases and attempts were not created.

Metadata refresh runs every300 seconds. Manual refresh is coalesced in the background. Explicit removals hide new sales without deleting existing rights or attempt history. Staff presentation and mapping edits survive refresh. Source group/cohort/schedule-owner changes hide a public listing for review.

Checkout pins source identity, descriptor, delivery mode, group/cohort, delivery dates and purchased access terms before payment. Later remapping/hiding cannot substitute a buyer's curriculum. A source reschedule does not silently extend historical delivery rights. An active administrator may preview and explicitly amend dates for the same group, with a reason, optimistic preview fingerprint and retained amendment history. Purchased mode and commercial expiry remain intact.

Applied phase1 migrations: catalog0015, commerce0014, learning0009, in addition to the earlier additive catalogue/learning migrations. Delivery playback adds learning0010 (one integer duration field); its release receipt records the production application. Runtime uses lms_app; schema changes use the verified owner connection.

Monthly work migration learning0011 is applied in the destination: five new local-only work/file/coaching tables, four FORCE RLS learner policies and four parent identity triggers. The full learning-schema backup was verified and preexisting data signatures were unchanged. See [work release](../WORK-RELEASE-20261202.md).

Current destination migrations also include attendance0012, achievement0013 and scoped sales0014, with11 learner FORCE RLS tables. catalog0016 stores only explicit Source-ID/token-price metadata; commerce0015 pins those Source references on fixed-instalment plans. Financial binding histories, local work/files and completion evidence remain destination-only. [Current deployment](../SCOPED-SALES-PRODUCTION-20261202.json).

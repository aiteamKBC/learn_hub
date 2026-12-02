# Kit 01 — source reading contract

The current source is the complete v2 catalogue and live curriculum API, not the original four-material v1 pilot. See [ROADMAP](../ROADMAP.md) for the authoritative-content agreement.

Source PRs897/899 added all native and legacy catalogue/content/media reads. PRs902/903 add delivery schedules and recording grants. The deployed source commit is `eef99f6f3884ba1cdbed60951b327760d8482118`; CI/CD46771896067 passed, including its deployment and monitoring gates.

All SQL uses independent READ ONLY connections with statement/response limits. The package adds no source models, migrations, tables, student accounts, progress, attempts, attendance or calendar writes. Service reads isolate browser cookies, require the scoped expiring bearer, and reject POST. Answer definitions stay between trusted backends.

Deployed HTTPS checks read399 catalogue records (272 active,36 legacy). Unchanged catalogue refreshes return248 bytes. Real source PDF and S3 recording range requests returned206 with correct file signatures; an unrelated occurrence could not obtain a recording grant (404). Delivery checks read38,10 and40 sessions across three actual modules; ready recordings were available in two.49 hermetic source tests passed, including routed HTTP delivery/recording dispatch.

Recording grants respect source visibility, processing readiness, duplicate media identities and the November2026 Bunny cutover. Old Azure files cannot bypass pending Bunny conversion. Ready media receive a five-minute source signature; files remain in the existing source storage. Meeting references preserve the source replacement/shared-schedule rules without joining or changing a meeting.

Both day/night task settings retain the same six export references. Keep the existing mutable image release process, source CI freshness guard, autoscaling and business settings. Do not raise daytime desired counts during the intentional night transition. The bearer expires8 December2026 at19:03 Cairo. Rotate its pinned references on both services and the destination together; never print it.

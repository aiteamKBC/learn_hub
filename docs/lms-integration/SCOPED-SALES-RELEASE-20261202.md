# Explicit Source selections and purchases

Status: implemented and actual browser acceptance PASS; final regression and reviewed deployment pending. Production currently remains PR42/main7b0f4a67. No Source code/configuration/database changes are included.

Staff can price a lecture, week or named stage using actual Source activity IDs, publish/hide its token offer and revise it. Paid selections retain their old IDs and one canonical learner history. Changing a sold selection creates a new offer; title/price changes require optimistic versions. Hiding an unchanged offer works during Source outages. Public responses expose price/title/count, not private activities or answers.

A personal learner sees server-priced selected offers and a full-course token price, confirms the current version/price and wallet balance, and opens only the paid IDs. Purchasing another part, a full token course or verified full cash order retains notes, attempts and progress. Refund/expiry evaluates each independent receipt. Live subscriptions are checked at request time and prevent duplicate charging. Explicit administrator revocation wins. Group/mode/source remapping cannot silently substitute the purchased material.

Every protected activity, attempt, recording, file and upload rechecks selection. Unpaid outline rows show a purchase path; the backend rejects direct unpaid requests before obtaining Source content. Completion certificates require the whole current Required set. Source fixed-instalment plans reuse the native immutable payment ledger, with real Source IDs instead of cloned native lectures. Fully paid plans retain native full-course/future-content semantics.

Additive destination migrations: catalog0016 creates global LmsTokenOffer metadata; commerce0015 adds an empty-default lms_scope JSON field to existing plans; learning0014 creates one FORCE RLS receipt binding with parent/identity triggers and adds the local partial enrolment source. No Source DDL/DML and no curriculum copies.

Actual Source browser acceptance: create10token reading offer -> learner buys -> unpaid quiz404 and other learner404 -> staff revises sold selection to20token quiz -> old reading/notes retained -> learner buys quiz in the same history -> unpaid video404 ->30token full upgrade in the same history -> remaining video opens. Wallet debits exactly60tokens. Local stage ledger callbacks unlock exact stage IDs then the full module. Desktop/mobile/dark, no overflow, browser exceptions or API5xx. [Browser receipt](validation-scoped-sales-browser-20261202.json).

All actors/credits/settlements exist only in isolated workspace_review Postgres. Stage settlement is a synthetic local callback, not evidence of real funds or completed native provider collection. Generic native lecture-token unlocks remain separately disabled; this Source-specific flow does not enable them. Existing native paid/free checkout and source-independent authoring are preserved.

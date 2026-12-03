# C1: Coach add-on (B2C and B2B, recorded and live)

Status: draft. Waiting for the user to approve it before the build starts.

## Goal
A learner can buy a coach with a course. An admin assigns the coach. The learner then books
1:1 sessions (up to a set number), messages the coach, and the coach follows their progress.
All the logic and screens are built now. They show up for a course as soon as that course is
on sale **and** an admin has switched on coaching for it. Until then they stay hidden. Nothing
is faked.

## Decisions already made by the user
- Price: one-off add-on per course, set by the admin for each course.
- Sessions: the number of included sessions is set by the admin for each course.
- What the learner gets: 1:1 booked sessions, messages, and progress follow-up.
- Coach: the admin assigns one after the purchase.
- B2B: chosen per seat at seat purchase.
- B2C and B2B can both buy coaching later, after the course has started.
- Coaching ends when access ends (refund, seat release or departure).
- Applies to recorded and live courses.

## Design (all additive: new tables, new nullable columns, no data changed)

### Data
| Table | Purpose |
|---|---|
| `coaching_offers` | One row per `catalog.Course`: `price_minor` (GBP), `sessions_included`, `is_active`. |
| `coaching_plans` | What one learner is entitled to: learner, course, `org_id` (nullable for B2C), source (`order_item` / `seat_allocation` / `personal_live_seat` / `live_attendee` / `coaching_order`), `sessions_total`, `coach` (nullable until assigned), `status` (awaiting_coach, active, ended), `ended_reason`. |
| `coaching_orders` | A coaching-only purchase made after the course started (its own Stripe checkout, kind `coaching_addon`). This avoids the existing one-row-per-course limit on `OrderItem`. |
| `coach_slots` / `coach_bookings` | Coach availability and booked 1:1 sessions. A booking uses one session from the plan. A cancel more than 24h ahead gives the session back. |
| `coaching_messages` | Message thread per plan (learner and coach; the admin can read it). Plain text through `core.html.plain`. |
| New nullable columns | `CartItem.with_coaching`, `OrderItem.coaching_minor`, `SeatPurchase.coached_seats` and `coaching_unit_minor`, `SeatAllocation.coached`. |

RLS: company rows carry `org_id` with FORCE RLS like every other company table. B2C rows
follow the same pattern existing mixed tables use (checked against `test_rls.py` during the build).

### Buying
- **B2C cart:** a "Add a coach (+£X, N sessions)" option on each eligible cart line. The
  price goes into `price_cart()` as its own Stripe line. `fulfil_order()` creates the plan.
- **B2B seats:** on the seat checkout, "How many seats include a coach?" (0..quantity). When
  seats are given out, the admin ticks which people get one. Live booking works the same way.
- **Later purchase:** "Add a coach" button on the learner's course page (B2C), and on the
  employer's seat list per person (B2B). It's a separate small checkout.
- Eligibility: the course is sellable (or the learner already has access) and the offer is active.

### Ending
Hooks in `request_refund`, `release_seat`, `process_refund`, `apply_departure` and live
seat cancellation end the plan, cancel future bookings, and keep the history read-only. A
refund of the course also refunds the coaching line paid with it.

### Screens
1. **Console › course › Coaching:** switch on, price, sessions.
2. **Console › Coaching › Assign:** queue of plans awaiting a coach; pick a coach from the
   approved coaches (the 12 KBC coaches are already in the system). The learner and coach are notified.
3. **Cart / checkout (B2C)** and **seat checkout + seat list (B2B):** the options above.
4. **Learner › My coach** (in the course): coach card, sessions left, book a slot, upcoming
   sessions, message thread.
5. **Coach workspace:** my learners (course, progress %, last active, sessions used), my
   slots (read-only; the admin adds them), bookings, messages.
2b. **Console › Coaching › Slots:** admin adds and removes slots for each coach.
6. Employer report: a "Coach" column on the seat list.

Every screen has loading, empty and error states, light and dark mode, works on a phone, and
uses the existing art and motion rules.

### Notifications
New wording in an insert-only data migration: coach assigned (learner and coach), session
booked or cancelled, new message, coaching ended.

## Proof
- Backend tests for each part: buying (B2C, B2B, later), quota, assignment, messages, ending
  on every route, permissions (a coach sees only their learners; RLS between companies).
- Contract test: new prefixes added to `TYPED_PREFIXES`.
- E2E (`tools/harness/e2e_c1.js`) on a local or `e2e` database with fake Stripe: buy with a
  coach, assign, book, message, refund ends it.
- Phone check and light and dark screenshots.

## Answers (user, 2026-12-03)
1. Price currency: **GBP only**.
2. Coach availability: **admin only** creates slots, in the console. The coach workspace shows
   slots read-only (no add/remove there).
3. Coaching bought later: **no refund on its own**. It still ends (no refund) when course access ends.
   Coaching paid together with the course is refunded with the course.
4. Admin **can reassign** a learner to another coach. Messages and past sessions stay.

Status: approved, build started.

## Migrations the user must run
New tables and nullable columns only. Listed in `docs/build-status.md` when built; run with
`python manage.py migrate --database owner` after approval.

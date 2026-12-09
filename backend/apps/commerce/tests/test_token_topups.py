"""B2C-04 tests: token top-up webhook fulfillment & idempotency."""

import uuid
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

from apps.commerce import token_api, wallet, webhooks
from apps.commerce.models import Currency, FxRate, TokenGrant, TokenLedgerEntry, TokenPack, TokenRate
from apps.identity.models import User
from core.tenancy import tenant_context
from core.tests.base import SchemaTransactionTestCase


class TokenPackWebhookTest(SchemaTransactionTestCase):
    def setUp(self):
        tag = uuid.uuid4().hex[:8]
        with tenant_context(user_id=None, staff=True):
            self.user = User.objects.create_user(
                f"topup-test-{tag}@learnhub-demo.com",
                "test123",
                is_staff=False,
            )
            from apps.commerce.models import PriceTier

            self.tier, _ = PriceTier.objects.get_or_create(
                name=f"Pack Tier {tag}", defaults={"gbp_minor": 500}
            )
            self.pack = TokenPack.objects.create(
                name=f"50 Tokens {tag}",
                token_amount=50,
                price_tier=self.tier,
                is_active=True,
                sort_order=1,
            )

    def _session(self, *, session_id=None, kind="token_pack", extra_meta=None):
        sid = session_id or f"cs_test_{uuid.uuid4().hex[:12]}"
        meta = {
            "kind": kind,
            "id": str(self.pack.id),
            "user_id": str(self.user.id),
            "token_amount": "50",
        }
        if extra_meta:
            meta.update(extra_meta)
        return {
            "id": sid,
            "payment_status": "paid",
            "amount_total": 500,
            "currency": "gbp",
            "metadata": meta,
        }

    def test_pack_fulfil_creates_grant(self):
        session = self._session()
        with tenant_context(staff=True):
            webhooks._fulfil_token_pack(session, session["metadata"])
        with tenant_context(user_id=str(self.user.id), staff=True):
            self.assertEqual(wallet.get_balance(self.user), 50)
            grant = TokenGrant.objects.filter(user=self.user).first()
            self.assertIsNotNone(grant)
            self.assertEqual(grant.source, "pack")
            self.assertEqual(grant.amount, 50)
            self.assertEqual(grant.unit_cost_gbp, Decimal("10.0000"))

    def test_pack_fulfil_idempotent(self):
        session = self._session(session_id="cs_test_idem_pack")
        with tenant_context(staff=True):
            webhooks._fulfil_token_pack(session, session["metadata"])
            webhooks._fulfil_token_pack(session, session["metadata"])
        with tenant_context(user_id=str(self.user.id), staff=True):
            self.assertEqual(wallet.get_balance(self.user), 50)
            self.assertEqual(TokenGrant.objects.filter(user=self.user).count(), 1)

    def test_pack_fulfil_ignores_unpaid(self):
        session = self._session()
        session["payment_status"] = "unpaid"
        with tenant_context(staff=True):
            webhooks._fulfil_token_pack(session, session["metadata"])
        with tenant_context(user_id=str(self.user.id), staff=True):
            self.assertEqual(wallet.get_balance(self.user), 0)

    def test_foreign_currency_pack_uses_frozen_gbp_cost_not_foreign_minor_units(self):
        session = self._session()
        session.update({"currency": "jpy", "amount_total": 2000})
        session["metadata"].update(
            {
                "quote_version": "1",
                "amount_minor": "2000",
                "currency": "JPY",
                "currency_exponent": "0",
                "stripe_amount": "2000",
                "gbp_minor": "1000",
                "fx_rate": "200",
            }
        )
        with tenant_context(staff=True):
            webhooks._fulfil_token_pack(session, session["metadata"])
            grant = TokenGrant.objects.get(user=self.user)
            self.assertEqual(grant.unit_cost_gbp, Decimal("20.0000"))
            self.assertEqual(grant.purchase_quote["currency"], "JPY")
            self.assertEqual(grant.purchase_quote["amount_minor"], 2000)

    def test_pack_fulfil_creates_ledger_entry(self):
        session = self._session()
        with tenant_context(staff=True):
            webhooks._fulfil_token_pack(session, session["metadata"])
        with tenant_context(user_id=str(self.user.id), staff=True):
            entry = TokenLedgerEntry.objects.filter(user=self.user, kind="grant").first()
            self.assertIsNotNone(entry)
            self.assertEqual(entry.amount, 50)
            self.assertEqual(entry.balance_after, 50)


class TokenTopUpWebhookTest(SchemaTransactionTestCase):
    def setUp(self):
        tag = uuid.uuid4().hex[:8]
        with tenant_context(user_id=None, staff=True):
            self.user = User.objects.create_user(
                f"topup-custom-{tag}@learnhub-demo.com",
                "test123",
                is_staff=False,
            )
            from django.utils import timezone

            self.rate = TokenRate.objects.create(
                tokens_per_gbp_minor=Decimal("0.1000"),
                effective_from=timezone.now(),
                created_by=None,
            )

    def _session(self, *, session_id=None, token_amount=100, gbp_minor=1000):
        sid = session_id or f"cs_test_{uuid.uuid4().hex[:12]}"
        return {
            "id": sid,
            "payment_status": "paid",
            "amount_total": gbp_minor,
            "currency": "gbp",
            "metadata": {
                "kind": "token_topup",
                "user_id": str(self.user.id),
                "token_amount": str(token_amount),
                "amount_minor": str(gbp_minor),
                "currency": "GBP",
                "rate_id": str(self.rate.id),
                "gbp_minor": str(gbp_minor),
            },
        }

    def test_topup_fulfil_creates_grant(self):
        session = self._session()
        with tenant_context(staff=True):
            webhooks._fulfil_token_topup(session, session["metadata"])
        with tenant_context(user_id=str(self.user.id), staff=True):
            self.assertEqual(wallet.get_balance(self.user), 100)
            grant = TokenGrant.objects.filter(user=self.user).first()
            self.assertIsNotNone(grant)
            self.assertEqual(grant.source, "topup")
            self.assertEqual(grant.amount, 100)
            self.assertEqual(grant.unit_cost_gbp, Decimal("10.0000"))

    def test_topup_fulfil_idempotent(self):
        session = self._session(session_id="cs_test_idem_topup")
        with tenant_context(staff=True):
            webhooks._fulfil_token_topup(session, session["metadata"])
            webhooks._fulfil_token_topup(session, session["metadata"])
        with tenant_context(user_id=str(self.user.id), staff=True):
            self.assertEqual(wallet.get_balance(self.user), 100)
            self.assertEqual(TokenGrant.objects.filter(user=self.user).count(), 1)

    def test_paid_quote_is_frozen_and_replay_does_not_replace_it(self):
        session = self._session()
        session["metadata"].update(
            {
                "quote_version": "1",
                "currency_exponent": "2",
                "stripe_amount": "1000",
                "fx_rate": "1",
                "token_rate": "0.1000",
            }
        )
        with tenant_context(staff=True):
            webhooks._fulfil_token_topup(session, session["metadata"])
            webhooks._fulfil_token_topup(session, session["metadata"])
            grant = TokenGrant.objects.get(user=self.user)
            self.assertEqual(grant.purchase_quote["amount_minor"], 1000)
            self.assertEqual(grant.purchase_quote["currency"], "GBP")
            self.assertEqual(grant.purchase_quote["paid_tokens"], 100)
            self.assertEqual(grant.purchase_quote["bonus_tokens"], 0)
            self.assertEqual(grant.purchase_quote["tokens_per_gbp_minor"], "0.1000")
            self.assertEqual(TokenLedgerEntry.objects.filter(grant=grant).count(), 1)

    def test_paid_quote_amount_mismatch_never_grants_tokens(self):
        session = self._session()
        session["metadata"].update(
            {
                "quote_version": "1",
                "currency_exponent": "2",
                "stripe_amount": "999",
                "fx_rate": "1",
                "token_rate": "0.1000",
            }
        )
        with tenant_context(staff=True):
            with self.assertRaises(ValueError):
                webhooks._fulfil_token_topup(session, session["metadata"])
            self.assertEqual(wallet.get_balance(self.user), 0)

    def test_wallet_grants_exposes_only_the_owner_purchase_quote(self):
        session = self._session()
        session["metadata"].update(
            {
                "quote_version": "1",
                "currency_exponent": "2",
                "stripe_amount": "1000",
                "fx_rate": "1",
                "token_rate": "0.1000",
            }
        )
        with tenant_context(staff=True):
            webhooks._fulfil_token_topup(session, session["metadata"])
            other = User.objects.create_user(f"other-{uuid.uuid4().hex[:8]}@example.test", "test123")
        self.client.force_login(other)
        response = self.client.get("/api/v1/commerce/tokens/wallet/grants")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [])
        self.client.force_login(self.user)
        response = self.client.get("/api/v1/commerce/tokens/wallet/grants")
        self.assertEqual(response.status_code, 200)
        quote = response.json()[0]["purchase_quote"]
        self.assertEqual((quote["amount_minor"], quote["currency"], quote["paid_tokens"]), (1000, "GBP", 100))

    def test_topup_fulfil_ignores_unpaid(self):
        session = self._session()
        session["payment_status"] = "unpaid"
        with tenant_context(staff=True):
            webhooks._fulfil_token_topup(session, session["metadata"])
        with tenant_context(user_id=str(self.user.id), staff=True):
            self.assertEqual(wallet.get_balance(self.user), 0)

    def test_topup_zero_amount_ignored(self):
        session = self._session(token_amount=0)
        with tenant_context(staff=True):
            webhooks._fulfil_token_topup(session, session["metadata"])
        with tenant_context(user_id=str(self.user.id), staff=True):
            self.assertEqual(wallet.get_balance(self.user), 0)

    def test_dispatch_routes_token_pack(self):
        """dispatch() routes kind=token_pack to _fulfil_token_pack."""
        session = {
            "id": f"cs_test_{uuid.uuid4().hex[:12]}",
            "payment_status": "paid",
            "amount_total": 500,
            "currency": "gbp",
            "metadata": {
                "kind": "token_pack",
                "id": str(uuid.uuid4()),
                "user_id": str(self.user.id),
                "token_amount": "25",
            },
        }
        event = {
            "type": "checkout.session.completed",
            "data": {"object": session},
        }
        with tenant_context(staff=True):
            webhooks.dispatch(event)
        with tenant_context(user_id=str(self.user.id), staff=True):
            self.assertEqual(wallet.get_balance(self.user), 25)

    def test_dispatch_routes_token_topup(self):
        """dispatch() routes kind=token_topup to _fulfil_token_topup."""
        session = self._session(token_amount=30, gbp_minor=300)
        event = {
            "type": "checkout.session.completed",
            "data": {"object": session},
        }
        with tenant_context(staff=True):
            webhooks.dispatch(event)
        with tenant_context(user_id=str(self.user.id), staff=True):
            self.assertEqual(wallet.get_balance(self.user), 30)

    def test_checkout_converts_currency_minor_units_before_applying_token_rate(self):
        from django.utils import timezone

        # The same GBP 10 equivalent must buy the same number of tokens in every payable
        # currency. Top-ups are only accepted in GBP or USD (manager's decision, 2026-12-08);
        # the zero- and three-decimal cases this test used to cover (JPY/KWD) are no longer
        # reachable, but the per-currency rate -> gbp_minor conversion is still exercised by USD.
        cases = [("USD", 2, "2", 2000)]
        with tenant_context(staff=True):
            for code, exponent, rate, amount_minor in cases:
                currency, _ = Currency.objects.update_or_create(
                    code=code,
                    defaults={
                        "name": code,
                        "exponent": exponent,
                        "is_active": True,
                        "stripe_supported": True,
                    },
                )
                FxRate.objects.update_or_create(
                    currency=currency,
                    rate_date=timezone.localdate(),
                    defaults={"rate": Decimal(rate), "source": "manual"},
                )
                body = token_api.TopUpCheckoutIn(
                    amount_minor=amount_minor,
                    currency=code,
                    success_url="http://localhost/success",
                    cancel_url="http://localhost/cancel",
                )
                with (
                    self.subTest(currency=code),
                    patch.object(token_api, "_personal_only"),
                    patch.object(
                        token_api.gateway,
                        "create_checkout_session",
                        return_value={"url": "https://test.invalid"},
                    ) as checkout,
                ):
                    token_api.topup_checkout(SimpleNamespace(user=self.user), body)
                    self.assertEqual(checkout.call_args.kwargs["metadata"]["gbp_minor"], "1000")
                    self.assertEqual(checkout.call_args.kwargs["metadata"]["token_amount"], "100")

    def test_checkout_attempts_are_distinct_but_retries_keep_their_key(self):
        with tenant_context(staff=True):
            Currency.objects.update_or_create(
                code="GBP",
                defaults={
                    "name": "Pound sterling",
                    "exponent": 2,
                    "is_active": True,
                    "stripe_supported": True,
                },
            )
            attempt = uuid.uuid4()
            body = token_api.TopUpCheckoutIn(
                amount_minor=1000,
                currency="GBP",
                success_url="http://localhost/success",
                cancel_url="http://localhost/cancel",
                attempt_id=attempt,
            )
            with (
                patch.object(token_api, "_personal_only"),
                patch.object(
                    token_api.gateway, "create_checkout_session", return_value={"url": "https://test.invalid"}
                ) as checkout,
            ):
                token_api.topup_checkout(SimpleNamespace(user=self.user), body)
                first_key = checkout.call_args.kwargs["idempotency_key"]
                token_api.topup_checkout(SimpleNamespace(user=self.user), body)
                self.assertEqual(checkout.call_args.kwargs["idempotency_key"], first_key)
                body.attempt_id = uuid.uuid4()
                token_api.topup_checkout(SimpleNamespace(user=self.user), body)
                self.assertNotEqual(checkout.call_args.kwargs["idempotency_key"], first_key)

    def test_checkout_to_paid_or_failed_webhook_with_mocked_payment_provider(self):
        with tenant_context(staff=True):
            Currency.objects.update_or_create(
                code="GBP",
                defaults={
                    "name": "Pound sterling",
                    "exponent": 2,
                    "is_active": True,
                    "stripe_supported": True,
                },
            )
        self.client.force_login(self.user)
        with patch.object(
            token_api.gateway, "create_checkout_session", return_value={"url": "https://test.invalid"}
        ) as checkout:
            response = self.client.post(
                "/api/v1/commerce/tokens/topup/checkout",
                {
                    "amount_minor": 1000,
                    "currency": "GBP",
                    "success_url": "http://localhost/success",
                    "cancel_url": "http://localhost/cancel",
                    "attempt_id": str(uuid.uuid4()),
                },
                content_type="application/json",
            )
        self.assertEqual(response.status_code, 200, response.content)
        meta = checkout.call_args.kwargs["metadata"]
        unpaid = {
            "id": f"cs_test_{uuid.uuid4().hex}",
            "payment_status": "unpaid",
            "amount_total": 1000,
            "currency": "gbp",
            "metadata": meta,
        }
        with tenant_context(staff=True):
            webhooks.dispatch({"type": "checkout.session.completed", "data": {"object": unpaid}})
            webhooks.dispatch({"type": "checkout.session.async_payment_failed", "data": {"object": unpaid}})
            self.assertEqual(wallet.get_balance(self.user), 0)
            paid = {**unpaid, "id": f"cs_test_{uuid.uuid4().hex}", "payment_status": "paid"}
            event = {"type": "checkout.session.async_payment_succeeded", "data": {"object": paid}}
            webhooks.dispatch(event)
            webhooks.dispatch(event)
            self.assertEqual(wallet.get_balance(self.user), 100)
            self.assertEqual(TokenGrant.objects.filter(user=self.user).count(), 1)
            self.assertEqual(TokenGrant.objects.get(user=self.user).purchase_quote["amount_minor"], 1000)

    def test_company_member_cannot_start_personal_topup(self):
        from django.utils import timezone

        from apps.org.models import Organization, OrgMember

        with tenant_context(staff=True):
            org = Organization.objects.create(
                name="Test company", slug=f"company-{uuid.uuid4().hex[:8]}", status="active"
            )
            OrgMember.objects.create(org=org, user=self.user, role="learner", joined_at=timezone.now())
        self.client.force_login(self.user)
        with patch.object(token_api.gateway, "create_checkout_session") as checkout:
            response = self.client.post(
                "/api/v1/commerce/tokens/topup/checkout",
                {
                    "amount_minor": 1000,
                    "currency": "GBP",
                    "success_url": "http://localhost/success",
                    "cancel_url": "http://localhost/cancel",
                    "attempt_id": str(uuid.uuid4()),
                },
                content_type="application/json",
            )
        self.assertEqual(response.status_code, 403, response.content)
        checkout.assert_not_called()

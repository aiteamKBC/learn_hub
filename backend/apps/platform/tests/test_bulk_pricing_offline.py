"""Bulk price contracts: no database or network access."""
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch
from uuid import uuid4

from django.core import signing
from pydantic import ValidationError

from apps.platform.console import pricing as api
from core.errors import ServiceError


class BulkPriceTests(TestCase):
    def setUp(self):
        self.checkout = self.enterContext(patch.object(api.pricing, "checkout_amount"))
        self.enterContext(patch.object(api, "staff"))
        self.request = SimpleNamespace(user=SimpleNamespace(id=uuid4()))
        self.rule = SimpleNamespace(id=uuid4(), applied_at=None, is_active=True, save=Mock())

    def test_direct_prices_do_not_snap_to_tiers(self):
        for action, percent, amount, expected in [
            ("percent", 10, None, 1100), ("percent", -10, None, 900),
            ("adjust", None, 123, 1123), ("adjust", None, -123, 877),
            ("fixed", None, 1234, 1234),
        ]:
            with self.subTest(action=action, amount=amount):
                self.assertEqual(api.direct_amount(1000, action, percent, amount), expected)
        self.assertEqual(api.direct_amount(1005, "percent", 10), 1106)

    def test_invalid_prices_rejected(self):
        for action, amount in [("adjust", -1000), ("fixed", 0), ("fixed", -1), ("fixed", 10**7 + 1)]:
            with self.subTest(action=action, amount=amount), self.assertRaises(ServiceError):
                api.direct_amount(1000, action, amount_minor=amount)

    def test_legacy_tier_action_rejected(self):
        with self.assertRaises(ValidationError):
            api.ConsoleRuleIn(name="Legacy", action="set_tier")

    def test_confirmation_required(self):
        with self.assertRaises(ServiceError) as error:
            api.apply_rule.__wrapped__(self.request, self.rule.id, api.ConsoleRuleApplyIn(preview_token=""))
        self.assertEqual(error.exception.code, "confirmation_required")

    def test_invalid_and_expired_tokens(self):
        body = api.ConsoleRuleApplyIn(preview_token="tampered", confirmed=True)
        with self.assertRaises(ServiceError) as error:
            api.apply_rule.__wrapped__(self.request, self.rule.id, body)
        self.assertEqual(error.exception.code, "stale_preview")
        with patch.object(signing, "loads", side_effect=signing.SignatureExpired()), self.assertRaises(ServiceError):
            api.apply_rule.__wrapped__(self.request, self.rule.id, body)

    def apply_context(self, token):
        self.enterContext(patch.object(api.connection, "cursor"))
        self.enterContext(patch.object(api.PricingRule, "objects"))
        self.enterContext(patch.object(api, "get_object_or_404", return_value=self.rule))
        self.enterContext(patch.object(signing, "loads", return_value=token))
        self.enterContext(patch.object(api, "rule_changes", return_value=([{"course_id": uuid4(), "to_gbp_minor": 1123}], 0, "current")))
        self.write = self.enterContext(patch.object(api, "_set_course_price"))
        self.audit = self.enterContext(patch.object(api, "audit_request"))
        self.enterContext(patch.object(api, "_rule_config", return_value={"version": 2}))
        return api.ConsoleRuleApplyIn(preview_token="signed", confirmed=True)

    def token(self, digest="current"):
        return {"rule": str(self.rule.id), "actor": str(self.request.user.id), "digest": digest}

    def test_stale_preview_has_no_writes(self):
        body = self.apply_context(self.token("old"))
        with self.assertRaises(ServiceError) as error:
            api.apply_rule.__wrapped__(self.request, self.rule.id, body)
        self.assertEqual(error.exception.code, "stale_preview")
        self.write.assert_not_called()

    def test_duplicate_and_disabled_rejected(self):
        body = self.apply_context(self.token())
        self.rule.applied_at = "already"
        with self.assertRaises(ServiceError) as error:
            api.apply_rule.__wrapped__(self.request, self.rule.id, body)
        self.assertEqual(error.exception.code, "already_applied")
        self.rule.applied_at, self.rule.is_active = None, False
        with self.assertRaises(ServiceError):
            api.apply_rule.__wrapped__(self.request, self.rule.id, body)
        self.write.assert_not_called()

    def test_apply_copies_prices_and_audits_all_changes(self):
        body = self.apply_context(self.token())
        self.assertEqual(api.apply_rule.__wrapped__(self.request, self.rule.id, body), {"updated": 1})
        self.assertTrue(self.write.call_args.kwargs["snapshot"])
        self.assertEqual(self.write.call_args.args[1:], (None, False, 1123))
        self.assertEqual(len(self.audit.call_args.args[4]["changes"]), 1)
        self.assertIsNotNone(self.rule.applied_at)

    def test_other_actor_cannot_apply_preview(self):
        token = self.token()
        token["actor"] = str(uuid4())
        body = self.apply_context(token)
        with self.assertRaises(ServiceError):
            api.apply_rule.__wrapped__(self.request, self.rule.id, body)
        self.write.assert_not_called()

    def preview_context(self, count=1, scope="all"):
        self.rule.scope, self.rule.target_id = scope, uuid4()
        self.rule.action, self.rule.percent = "percent", 10
        self.enterContext(patch.object(api, "_rule_config", return_value={"version": 2, "course_ids": [str(self.rule.target_id)]}))
        gbp = SimpleNamespace(code="GBP", exponent=2, stripe_supported=True, rounding="nearest")
        usd = SimpleNamespace(code="USD", exponent=2, stripe_supported=True, rounding="nearest")
        currencies = self.enterContext(patch.object(api.Currency, "objects"))
        currencies.filter.return_value.order_by.return_value = [gbp, usd]
        self.enterContext(patch.object(api.pricing, "latest_rate", return_value=2))
        self.enterContext(patch.object(api.pricing, "converted_minor", side_effect=lambda base, *_: base * 2))
        self.regional = [{"country": "US", "amount_minor": 1500}]
        regions = self.enterContext(patch.object(api.RegionalPrice, "objects"))
        regions.filter.return_value.order_by.return_value.values.return_value = self.regional
        amounts = Mock()
        self.usd = SimpleNamespace(currency_id="USD", is_locked=True, amount_minor=1777)
        amounts.all.return_value = [self.usd]
        amounts.order_by.return_value.values.return_value = [{"currency_id": "USD", "amount_minor": 1777, "is_locked": True}]
        self.price = SimpleNamespace(course_id=uuid4(), tier_id=uuid4(), updated_at="old", course=SimpleNamespace(title="Course", updated_at="old"), tier=SimpleNamespace(gbp_minor=1000, amounts=amounts))
        self.manager = self.enterContext(patch.object(api.CoursePrice, "objects"))
        self.qs = Mock()
        self.qs.filter.return_value = self.qs
        self.qs.distinct.return_value = self.qs
        self.qs.order_by.return_value = [self.price] * count
        self.manager.filter.return_value.exclude.return_value.select_related.return_value = self.qs

    def test_preview_preserves_overrides_and_excludes_private_free_courses(self):
        self.preview_context()
        changes, unchanged, digest = api.rule_changes(self.rule)
        self.assertEqual(unchanged, 0)
        self.assertEqual(changes[0]["to_gbp_minor"], 1100)
        self.assertEqual(changes[0]["currencies"][1]["after"], 1777)
        self.assertEqual(changes[0]["regional"], self.regional)
        self.assertIn("source_snapshot", changes[0])
        self.assertFalse(self.manager.filter.call_args.kwargs["is_free"])
        self.assertFalse(self.manager.filter.call_args.kwargs["course__is_free"])
        self.assertTrue(self.manager.filter.call_args.kwargs["course__owner_org_id__isnull"])
        self.manager.filter.return_value.exclude.assert_called_once_with(course__ownership="organization")
        self.usd.amount_minor = 1888
        self.assertNotEqual(api.rule_changes(self.rule)[2], digest)

    def test_preview_converts_unlocked_currency(self):
        self.preview_context()
        self.usd.is_locked = False
        self.assertEqual(api.rule_changes(self.rule)[0][0]["currencies"][1]["after"], 2200)

    def test_full_preview_not_truncated_and_scope_filters(self):
        self.preview_context(count=2001, scope="selected")
        self.assertEqual(len(api.rule_changes(self.rule)[0]), 2001)
        self.qs.filter.assert_called_with(course_id__in=[str(self.rule.target_id)])
        self.rule.scope = "category"
        api.rule_changes(self.rule)
        self.qs.filter.assert_called_with(course__category_id=self.rule.target_id)
        self.rule.scope = "instructor"
        api.rule_changes(self.rule)
        self.qs.filter.assert_called_with(course__instructor_links__user_id=self.rule.target_id)

    def test_unchanged_membership_is_fingerprinted(self):
        self.preview_context()
        self.rule.percent = 0
        changes, unchanged, digest = api.rule_changes(self.rule)
        self.assertEqual((changes, unchanged), ([], 1))
        self.qs.order_by.return_value = []
        self.assertNotEqual(api.rule_changes(self.rule)[2], digest)

    def test_boolean_or_fractional_minor_prices_rejected(self):
        for value in (True, 100.5):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                api.ConsoleRuleIn(name="Invalid", action="fixed", amount_minor=value)
        with self.assertRaises(ValidationError):
            api.ConsoleRuleApplyIn(preview_token="token", confirmed="true")

    def test_non_staff_stops_before_pricing_reads(self):
        with patch.object(api, "staff", side_effect=ServiceError("forbidden", "Console only", status=403)), patch.object(api, "rule_changes") as changes:
            with self.assertRaises(ServiceError):
                api.preview_rule(self.request, self.rule.id)
            changes.assert_not_called()

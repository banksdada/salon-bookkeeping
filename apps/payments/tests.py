import json
from apps.salon.utils import DEFAULT_HMRC_CATEGORIES
from unittest.mock import MagicMock, patch

import stripe
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from datetime import timedelta
from apps.payments.models import (
    PricingTier, TenantSubscription, PaymentMethod, Invoice,
    SubscriptionUsage, WebhookEvent,
)
from apps.salon.models import HMRCCategory
from apps.tenants.models import Tenant
from apps.core.models import Profile
from django.contrib.auth.models import User


class PaymentModelTests(TestCase):
    def test_pricing_tier_creation(self):
        tier = PricingTier.objects.create(
            name='Starter',
            price_per_month=15.00,
            stripe_product_id='prod_starter',
            stripe_price_id='price_starter',
        )
        self.assertEqual(tier.name, 'Starter')
        self.assertEqual(tier.price_per_month, 15.00)

    def test_subscription_creation(self):
        tenant = Tenant.objects.create()
        tier = PricingTier.objects.create(
            name='Starter',
            price_per_month=15.00,
            stripe_product_id='prod_starter',
            stripe_price_id='price_starter',
        )
        sub = TenantSubscription.objects.create(
            tenant=tenant,
            pricing_tier=tier,
            stripe_customer_id='cus_123',
            stripe_subscription_id='sub_123',
            status='active',
        )
        self.assertEqual(sub.status, 'active')
        self.assertEqual(sub.tenant, tenant)

    def test_payment_method_creation(self):
        tenant = Tenant.objects.create()
        pm = PaymentMethod.objects.create(
            tenant=tenant,
            stripe_payment_method_id='pm_123',
            card_last_four='4242',
            card_brand='visa',
        )
        self.assertEqual(pm.card_last_four, '4242')

    def test_invoice_creation(self):
        tenant = Tenant.objects.create()
        invoice = Invoice.objects.create(
            tenant=tenant,
            stripe_invoice_id='inv_123',
            amount=15.00,
            status='paid',
        )
        self.assertEqual(invoice.amount, 15.00)

    def test_subscription_usage_creation(self):
        tier = PricingTier.objects.create(
            name='Starter',
            price_per_month=15.00,
            stripe_product_id='prod_starter',
            stripe_price_id='price_starter',
        )
        tenant = Tenant.objects.create()
        usage = SubscriptionUsage.objects.create(
            tenant=tenant,
            pricing_tier=tier,
            year_month='2026-11',
            transaction_count=42,
        )
        self.assertEqual(usage.transaction_count, 42)

    def test_subscription_created_on_signup(self):
        """When a beautician signs up, a trial subscription is created."""
        # Create Starter tier
        tier = PricingTier.objects.create(
            name='Starter',
            price_per_month=15.00,
            stripe_product_id='prod_starter',
            stripe_price_id='price_starter',
        )

        # Simulate signup by creating user, tenant, profile, and subscription
        email = 'newbeautician@example.com'
        tenant = Tenant.objects.create()
        user = User.objects.create_user(email=email, username=email, password='testpass123')
        profile = Profile.objects.create(user=user, tenant=tenant)

        # Create subscription with trial
        trial_ends_at = timezone.now() + timedelta(days=14)
        subscription = TenantSubscription.objects.create(
            tenant=tenant,
            pricing_tier=tier,
            stripe_customer_id='cus_test_new',
            status='trialing',
            trial_ends_at=trial_ends_at,
        )

        # Verify subscription exists and is in trial
        self.assertEqual(subscription.status, 'trialing')
        self.assertIsNotNone(subscription.trial_ends_at)
        self.assertEqual(subscription.tenant, tenant)

    def test_payment_method_addition(self):
        """Payment method can be added to a tenant."""
        tenant = Tenant.objects.create()
        pm = PaymentMethod.objects.create(
            tenant=tenant,
            stripe_payment_method_id='pm_test_visa',
            card_last_four='4242',
            card_brand='visa',
            is_default=True,
        )
        self.assertEqual(pm.card_last_four, '4242')
        self.assertTrue(pm.is_default)
        self.assertEqual(pm.tenant, tenant)


class WebhookTests(TestCase):
    def setUp(self):
        self.tenant = Tenant.objects.create(name='Salon A', slug='salon-a')
        self.tier = PricingTier.objects.create(
            name='Starter', price_per_month=15.00,
            stripe_product_id='prod_starter', stripe_price_id='price_starter',
        )
        self.pro_tier = PricingTier.objects.create(
            name='Professional', price_per_month=50.00,
            stripe_product_id='prod_pro', stripe_price_id='price_pro',
        )
        self.subscription = TenantSubscription.objects.create(
            tenant=self.tenant, pricing_tier=self.tier,
            stripe_customer_id='cus_1', stripe_subscription_id='sub_1',
            status='trialing',
        )
        self.url = reverse('payments:webhook')

    def build_event(self, event_id, event_type, obj):
        return {'id': event_id, 'type': event_type, 'data': {'object': obj}}

    def post_event(self, event):
        with patch('apps.payments.webhooks.stripe.Webhook.construct_event', return_value=event):
            return self.client.post(
                self.url,
                data=json.dumps(event),
                content_type='application/json',
                HTTP_STRIPE_SIGNATURE='test-signature',
            )

    def test_successful_payment_is_idempotent(self):
        event = self.build_event('evt_1', 'invoice.payment_succeeded', {
            'id': 'inv_1', 'customer': 'cus_1', 'amount_paid': 1500,
            'amount_due': 1500, 'status': 'paid',
            'status_transitions': {'paid_at': 1700000000},
        })
        first = self.post_event(event)
        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.json()['status'], 'processed')
        self.assertEqual(Invoice.objects.count(), 1)
        self.assertEqual(Invoice.objects.get().status, 'paid')

        second = self.post_event(event)
        self.assertEqual(second.json()['status'], 'duplicate')
        self.assertEqual(Invoice.objects.count(), 1)
        self.assertEqual(WebhookEvent.objects.count(), 1)

    def test_failed_payment_marks_subscription_past_due(self):
        # Trialing subscriptions now stay trialing (see test_trial_failure.py);
        # past_due applies to paying (active) subscriptions.
        self.subscription.status = 'active'
        self.subscription.save()
        event = self.build_event('evt_2', 'invoice.payment_failed', {
            'id': 'inv_2', 'customer': 'cus_1', 'amount_due': 1500,
            'status': 'open',
        })
        self.post_event(event)
        self.subscription.refresh_from_db()
        self.assertEqual(self.subscription.status, 'past_due')
        self.assertEqual(Invoice.objects.get().status, 'uncollectible')

    def test_subscription_update_changes_status_and_tier(self):
        event = self.build_event('evt_3', 'customer.subscription.updated', {
            'id': 'sub_1', 'customer': 'cus_1', 'status': 'active',
            'cancel_at_period_end': True,
            'current_period_start': 1700000000,
            'current_period_end': 1700256000,
            'items': {'data': [{'price': {'id': 'price_pro'}}]},
        })
        self.post_event(event)
        self.subscription.refresh_from_db()
        self.assertEqual(self.subscription.status, 'active')
        self.assertEqual(self.subscription.pricing_tier, self.pro_tier)
        self.assertTrue(self.subscription.cancel_at_period_end)

    def test_payment_method_attached_is_scoped_to_tenant(self):
        other_tenant = Tenant.objects.create(name='Salon B', slug='salon-b')
        TenantSubscription.objects.create(
            tenant=other_tenant, pricing_tier=self.tier,
            stripe_customer_id='cus_2', stripe_subscription_id='sub_2',
        )
        event = self.build_event('evt_4', 'payment_method.attached', {
            'id': 'pm_1', 'customer': 'cus_2',
            'card': {'last4': '4242', 'brand': 'visa'},
        })
        self.post_event(event)
        method = PaymentMethod.objects.get()
        self.assertEqual(method.tenant, other_tenant)
        self.assertNotEqual(method.tenant, self.tenant)

    def test_unknown_event_type_is_ignored_but_recorded(self):
        event = self.build_event('evt_5', 'customer.foo.bar', {'id': 'cus_1'})
        response = self.post_event(event)
        self.assertEqual(response.json()['status'], 'ignored')
        self.assertEqual(WebhookEvent.objects.get().status, 'processed')

    def test_invalid_signature_returns_400(self):
        error = stripe.error.SignatureVerificationError('bad signature', 'header')
        with patch('apps.payments.webhooks.stripe.Webhook.construct_event', side_effect=error):
            response = self.client.post(
                self.url, data='{}', content_type='application/json',
                HTTP_STRIPE_SIGNATURE='bad',
            )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(WebhookEvent.objects.count(), 0)

    def test_handler_failure_returns_500_and_is_retryable(self):
        def boom(event_obj, tenant):
            raise RuntimeError('handler exploded')

        event = self.build_event('evt_6', 'invoice.created', {'id': 'inv_3'})
        with patch.dict('apps.payments.webhooks.HANDLERS', {'invoice.created': boom}):
            response = self.post_event(event)
        self.assertEqual(response.status_code, 500)
        self.assertEqual(WebhookEvent.objects.get().status, 'failed')

        with patch.dict('apps.payments.webhooks.HANDLERS', {
            'invoice.created': lambda obj, tenant: None,
        }):
            retry = self.post_event(event)
        self.assertEqual(retry.status_code, 200)
        self.assertEqual(retry.json()['status'], 'processed')
        self.assertEqual(WebhookEvent.objects.count(), 1)

    def test_deleted_subscription_marks_local_canceled(self):
        event = self.build_event('evt_7', 'customer.subscription.deleted', {
            'id': 'sub_1', 'customer': 'cus_1',
        })
        self.post_event(event)
        self.subscription.refresh_from_db()
        self.assertEqual(self.subscription.status, 'canceled')

    def test_successful_payment_activates_trial(self):
        event = self.build_event('evt_8', 'invoice.payment_succeeded', {
            'id': 'inv_4', 'customer': 'cus_1', 'amount_paid': 1500,
            'amount_due': 1500, 'status': 'paid',
        })
        self.post_event(event)
        self.subscription.refresh_from_db()
        self.assertEqual(self.subscription.status, 'active')

    def test_downgrade_changes_tier(self):
        event = self.build_event('evt_9', 'customer.subscription.updated', {
            'id': 'sub_1', 'customer': 'cus_1', 'status': 'active',
            'items': {'data': [{'price': {'id': 'price_starter'}}]},
        })
        self.subscription.pricing_tier = self.pro_tier
        self.subscription.save()
        self.post_event(event)
        self.subscription.refresh_from_db()
        self.assertEqual(self.subscription.pricing_tier, self.tier)

    def test_invoice_event_is_scoped_to_customer_tenant(self):
        other_tenant = Tenant.objects.create(name='Salon B', slug='salon-b')
        TenantSubscription.objects.create(
            tenant=other_tenant, pricing_tier=self.tier,
            stripe_customer_id='cus_2', stripe_subscription_id='sub_2',
        )
        event = self.build_event('evt_10', 'invoice.payment_succeeded', {
            'id': 'inv_5', 'customer': 'cus_2', 'amount_paid': 5000,
            'amount_due': 5000, 'status': 'paid',
        })
        self.post_event(event)
        invoice = Invoice.objects.get()
        self.assertEqual(invoice.tenant, other_tenant)

    def test_invoice_for_unlinked_customer_is_ignored(self):
        event = self.build_event('evt_12', 'invoice.created', {
            'id': 'inv_unlinked', 'customer': 'cus_unknown',
            'status': 'draft', 'amount_due': 1000,
        })
        response = self.post_event(event)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Invoice.objects.count(), 0)
        self.assertEqual(WebhookEvent.objects.get().status, 'processed')

    def test_refund_event_is_recorded_without_creating_invoices(self):
        event = self.build_event('evt_11', 'charge.refunded', {
            'id': 'ch_1', 'customer': 'cus_1', 'amount_refunded': 1500,
        })
        response = self.post_event(event)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Invoice.objects.count(), 0)
        self.assertEqual(WebhookEvent.objects.get().event_type, 'charge.refunded')


class SubscriptionAdminViewTests(TestCase):
    def setUp(self):
        self.tenant = Tenant.objects.create(name='Salon A', slug='salon-a')
        other = Tenant.objects.create(name='Salon B', slug='salon-b')
        tier = PricingTier.objects.create(
            name='Starter', price_per_month=15.00,
            stripe_product_id='prod_starter', stripe_price_id='price_starter',
        )
        TenantSubscription.objects.create(
            tenant=self.tenant, pricing_tier=tier,
            stripe_customer_id='cus_admin_a', stripe_subscription_id='sub_admin_a',
            status='trialing',
        )
        TenantSubscription.objects.create(
            tenant=other, pricing_tier=tier,
            stripe_customer_id='cus_admin_b', stripe_subscription_id='sub_admin_b',
            status='active',
        )
        self.staff = User.objects.create_user(
            username='staff', password='pw', is_staff=True,
        )
        self.regular = User.objects.create_user(username='regular', password='pw')
        self.url = reverse('payments:admin-subscriptions')

    def test_staff_sees_every_tenant(self):
        self.client.force_login(self.staff)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Salon A')
        self.assertContains(response, 'Salon B')

    def test_non_staff_is_forbidden(self):
        self.client.force_login(self.regular)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 403)


from django.core.cache import cache  # noqa: E402
from apps.frontend.signup_protection import make_token as make_signup_token  # noqa: E402


@override_settings(SIGNUP_INVITE_CODES=['BBU-TEST-1'], SIGNUP_INVITE_REQUIRED=True, SIGNUP_MIN_SECONDS=0)
class SignupFlowTests(TestCase):
    def setUp(self):
        cache.clear()  # sign-up attempts are rate limited per IP

    @patch('apps.payments.utils.create_subscription_with_trial', new=MagicMock(return_value=MagicMock(id='sub_signup_test')))
    @patch('apps.payments.utils.create_stripe_customer', return_value='cus_signup_test')
    def test_subscription_created_on_signup(self, _mock_customer):
        response = self.client.post('/auth/signup/', {
            'salon_name': 'New Salon',
            'email': 'newuser@example.com',
            'password': 'secure123',
            'password_confirm': 'secure123',
            'invite_code': 'BBU-TEST-1',
            'form_token': make_signup_token(),
            'accept_terms': 'on',
        })
        self.assertEqual(response.status_code, 302)

        user = User.objects.get(username='newuser@example.com')
        tenant = user.profile.tenant
        subscription = TenantSubscription.objects.get(tenant=tenant)
        self.assertEqual(subscription.status, 'trialing')
        self.assertIsNotNone(subscription.trial_ends_at)
        self.assertEqual(subscription.stripe_customer_id, 'cus_signup_test')
        self.assertEqual(HMRCCategory.objects.filter(tenant=tenant).count(), len(DEFAULT_HMRC_CATEGORIES))

    def test_signup_rejects_mismatched_passwords(self):
        response = self.client.post('/auth/signup/', {
            'salon_name': 'New Salon',
            'email': 'another@example.com',
            'password': 'secure123',
            'password_confirm': 'different123',
            'invite_code': 'BBU-TEST-1',
            'form_token': make_signup_token(),
            'accept_terms': 'on',
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username='another@example.com').exists())

    @patch('apps.payments.utils.create_subscription_with_trial', new=MagicMock(return_value=MagicMock(id='sub_seven')))
    @patch('apps.payments.utils.create_stripe_customer', return_value='cus_seven')
    def test_signup_trial_is_seven_days(self, _cust):
        from django.utils import timezone as tz
        self.client.post('/auth/signup/', self._signup_payload('seven@example.com', 'BBU-TEST-1'))
        user = User.objects.get(username='seven@example.com')
        subscription = TenantSubscription.objects.get(tenant=user.profile.tenant)
        remaining = subscription.trial_ends_at - tz.now()
        self.assertAlmostEqual(remaining.total_seconds(), 7 * 24 * 3600, delta=60)

    def _signup_payload(self, email, invite_code):
        return {
            'salon_name': 'Invite Salon',
            'email': email,
            'password': 'secure123',
            'password_confirm': 'secure123',
            'invite_code': invite_code,
            'form_token': make_signup_token(),
            'accept_terms': 'on',
        }

    def test_signup_rejected_without_invite_code(self):
        response = self.client.post('/auth/signup/', self._signup_payload('noinvite@example.com', ''))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username='noinvite@example.com').exists())

    def test_signup_rejected_with_wrong_invite_code(self):
        response = self.client.post('/auth/signup/', self._signup_payload('wrong@example.com', 'NOPE'))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username='wrong@example.com').exists())

    @override_settings(SIGNUP_INVITE_CODES=[])
    def test_signup_closed_when_no_codes_configured(self):
        response = self.client.post('/auth/signup/', self._signup_payload('closed@example.com', 'BBU-TEST-1'))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username='closed@example.com').exists())

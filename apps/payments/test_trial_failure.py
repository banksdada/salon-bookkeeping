from unittest.mock import patch

from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase

from apps.core.models import Profile
from apps.payments.models import PricingTier, TenantSubscription
from apps.payments.webhooks import handle_invoice_payment_failed
from apps.tenants.models import Tenant


class TrialFailureTests(TestCase):
    def setUp(self):
        tier = PricingTier.objects.create(
            name='Starter', price_per_month=15.00,
            stripe_product_id='prod_trial', stripe_price_id='price_trial',
        )
        self.tenant = Tenant.objects.create(name='Trial Salon', slug='trial-salon')
        self.owner = User.objects.create_user(
            'owner', email='owner@example.com', password='pw-12345-xyz')
        Profile.objects.create(user=self.owner, tenant=self.tenant)
        self.sub = TenantSubscription.objects.create(
            tenant=self.tenant, pricing_tier=tier,
            stripe_customer_id='cus_trial', status='trialing',
        )

    def invoice(self, invoice_id='in_trial'):
        return {'id': invoice_id, 'customer': 'cus_trial', 'amount_due': 1500,
                'currency': 'gbp', 'status': 'open'}

    def test_payment_failure_during_trial_keeps_trialing(self):
        handle_invoice_payment_failed(self.invoice(), self.tenant)
        self.sub.refresh_from_db()
        self.assertEqual(self.sub.status, 'trialing')

    def test_payment_failure_during_trial_sends_alert_email(self):
        handle_invoice_payment_failed(self.invoice('in_trial2'), self.tenant)
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertEqual(message.to, ['owner@example.com'])
        body = message.body.lower()
        self.assertIn('did not go through', body)
        self.assertIn('add a card', body)
        self.assertIn('settings', body)
        self.assertIn('trial', body)

    def test_email_failure_is_logged_and_does_not_raise(self):
        with patch('apps.payments.webhooks.send_mail', side_effect=OSError('smtp down')):
            with self.assertLogs('apps.payments.webhooks', level='ERROR'):
                handle_invoice_payment_failed(self.invoice(), self.tenant)
        self.sub.refresh_from_db()
        self.assertEqual(self.sub.status, 'trialing')

    def test_trial_without_owner_email_does_not_raise_or_send(self):
        self.owner.email = ''
        self.owner.save()
        handle_invoice_payment_failed(self.invoice(), self.tenant)
        self.assertEqual(len(mail.outbox), 0)
        self.sub.refresh_from_db()
        self.assertEqual(self.sub.status, 'trialing')

    def test_active_subscription_still_goes_past_due_without_email(self):
        self.sub.status = 'active'
        self.sub.save()
        handle_invoice_payment_failed(self.invoice(), self.tenant)
        self.sub.refresh_from_db()
        self.assertEqual(self.sub.status, 'past_due')
        self.assertEqual(len(mail.outbox), 0)

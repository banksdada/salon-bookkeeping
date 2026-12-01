from datetime import timedelta

from django.utils import timezone
from django.test import TestCase

from apps.payments.models import TenantSubscription
from apps.payments.test_access import make_account
from apps.payments.webhooks import handle_invoice_payment_succeeded


class ZeroPoundTrialInvoiceTests(TestCase):
    def test_a_zero_pound_invoice_during_trial_does_not_end_the_trial(self):
        tenant, _ = make_account(status='trialing', trial_ends_at=timezone.now() + timedelta(days=7))
        sub = TenantSubscription.objects.get(tenant=tenant)
        invoice = {'id': 'in_zero', 'customer': sub.stripe_customer_id, 'amount_paid': 0, 'status': 'paid'}
        handle_invoice_payment_succeeded(invoice, tenant)
        sub.refresh_from_db()
        self.assertEqual(sub.status, 'trialing')

    def test_a_real_payment_still_makes_the_account_active(self):
        tenant, _ = make_account(status='past_due')
        sub = TenantSubscription.objects.get(tenant=tenant)
        invoice = {'id': 'in_paid', 'customer': sub.stripe_customer_id, 'amount_paid': 3150, 'status': 'paid'}
        handle_invoice_payment_succeeded(invoice, tenant)
        sub.refresh_from_db()
        self.assertEqual(sub.status, 'active')

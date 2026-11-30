from datetime import date, timedelta
from unittest.mock import Mock, patch
from uuid import uuid4

from django.contrib.auth.models import User
from django.test import TestCase
from django.utils import timezone

from apps.core.models import Profile
from apps.payments.access import has_full_access
from apps.payments.models import PricingTier, TenantSubscription
from apps.salon.models import Transaction
from apps.tenants.models import Tenant


def make_account(status=None, trial_ends_at=None):
    """Create a tenant with a user and, optionally, a subscription in the given status."""
    token = uuid4().hex[:8]
    tenant = Tenant.objects.create(name=f'Salon {token}', slug=f'salon-{token}')
    user = User.objects.create_user(
        username=f'user{token}@example.com',
        email=f'user{token}@example.com',
        password='pw-12345!',
    )
    Profile.objects.create(user=user, tenant=tenant)
    if status is not None:
        tier, _ = PricingTier.objects.get_or_create(
            name='Starter',
            defaults={
                'price_per_month': 15,
                'stripe_product_id': 'prod_test_access',
                'stripe_price_id': 'price_test_access',
            },
        )
        TenantSubscription.objects.create(
            tenant=tenant,
            pricing_tier=tier,
            stripe_customer_id=f'cus_{token}',
            status=status,
            trial_ends_at=trial_ends_at,
        )
    return tenant, user


class HasFullAccessTests(TestCase):
    def test_no_billing_record_keeps_full_access(self):
        tenant, _ = make_account(status=None)
        self.assertTrue(has_full_access(tenant))

    def test_trial_still_running_has_full_access(self):
        tenant, _ = make_account('trialing', timezone.now() + timedelta(days=3))
        self.assertTrue(has_full_access(tenant))

    def test_expired_trial_is_read_only(self):
        tenant, _ = make_account('trialing', timezone.now() - timedelta(days=1))
        self.assertFalse(has_full_access(tenant))

    def test_active_subscription_has_full_access(self):
        tenant, _ = make_account('active')
        self.assertTrue(has_full_access(tenant))

    def test_past_due_keeps_full_access_during_retries(self):
        tenant, _ = make_account('past_due')
        self.assertTrue(has_full_access(tenant))

    def test_canceled_is_read_only(self):
        tenant, _ = make_account('canceled')
        self.assertFalse(has_full_access(tenant))


class ReadOnlyAccountTests(TestCase):
    def setUp(self):
        self.tenant, self.user = make_account('trialing', timezone.now() - timedelta(days=1))
        self.client.force_login(self.user)
        self.recent = Transaction.objects.create(
            tenant=self.tenant, beautician=self.user, amount=40,
            transaction_type='INCOME', category='Services',
            date=date.today(), description='Recent cut',
        )
        self.old = Transaction.objects.create(
            tenant=self.tenant, beautician=self.user, amount=90,
            transaction_type='INCOME', category='Services',
            date=date.today() - timedelta(days=60), description='Old colour',
        )

    def test_dashboard_stays_visible(self):
        response = self.client.get('/dashboard/')
        self.assertEqual(response.status_code, 200)

    def test_creating_a_transaction_is_blocked(self):
        before = Transaction.objects.filter(tenant=self.tenant).count()
        response = self.client.post('/transactions/create/', {
            'amount': '10.00', 'transaction_type': 'INCOME', 'category': 'Services',
            'date': date.today().isoformat(), 'description': 'Blocked',
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Transaction.objects.filter(tenant=self.tenant).count(), before)

    def test_transaction_list_shows_only_last_30_days(self):
        response = self.client.get('/transactions/')
        self.assertEqual(response.status_code, 200)
        shown = list(response.context['transactions'])
        self.assertIn(self.recent, shown)
        self.assertNotIn(self.old, shown)

    def test_reports_are_locked(self):
        response = self.client.get('/reports/profit-loss/')
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, '/api/payments/methods/')

    def test_export_api_is_locked(self):
        response = self.client.get('/api/api/export/')
        self.assertEqual(response.status_code, 403)

    def test_tax_setaside_api_is_locked(self):
        response = self.client.get('/api/api/tax-setaside/')
        self.assertEqual(response.status_code, 403)

    def test_api_writes_are_blocked_but_reads_allowed(self):
        writes = self.client.post('/api/transactions/', {}, content_type='application/json')
        self.assertEqual(writes.status_code, 403)
        reads = self.client.get('/api/transactions/')
        self.assertEqual(reads.status_code, 200)

    @patch('apps.payments.views.stripe.SetupIntent.create', return_value=Mock(client_secret='seti_test'))
    def test_adding_a_card_stays_open_so_they_can_subscribe(self, _mock_intent):
        response = self.client.get('/api/payments/methods/add/')
        self.assertEqual(response.status_code, 200)


class ActiveAccountTests(TestCase):
    def setUp(self):
        self.tenant, self.user = make_account('active')
        self.client.force_login(self.user)

    def test_creating_a_transaction_still_works(self):
        response = self.client.post('/transactions/create/', {
            'amount': '25.00', 'transaction_type': 'INCOME', 'category': 'Services',
            'date': date.today().isoformat(), 'description': 'Paid account',
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Transaction.objects.filter(tenant=self.tenant, description='Paid account').exists())

    def test_reports_open(self):
        response = self.client.get('/reports/profit-loss/')
        self.assertEqual(response.status_code, 200)

    def test_export_open(self):
        response = self.client.get(
            '/api/api/export/',
            {'beautician_id': self.user.id, 'start_date': '2026-01-01', 'end_date': '2026-12-31'},
        )
        self.assertEqual(response.status_code, 200)


class DashboardAccessTests(TestCase):
    def test_dashboard_shows_the_tax_pot_for_the_current_tax_year(self):
        from apps.reporting.tax import tax_year_for
        tenant, user = make_account('active')
        Transaction.objects.create(
            tenant=tenant, beautician=user, transaction_type='TAX_SET_ASIDE',
            category='', amount='123.45', date=timezone.now().date(),
            tax_year=tax_year_for(timezone.now().date()),
        )
        self.client.force_login(user)
        response = self.client.get('/dashboard/')
        self.assertContains(response, 'Tax pot')
        self.assertContains(response, '£123.45 set aside of')

    def test_read_only_account_sees_trial_ended_banner(self):
        tenant, user = make_account('trialing', timezone.now() - timedelta(days=1))
        self.client.force_login(user)
        response = self.client.get('/dashboard/')
        self.assertContains(response, 'Your free trial has ended')

    def test_full_access_account_sees_no_banner(self):
        tenant, user = make_account('active')
        self.client.force_login(user)
        response = self.client.get('/dashboard/')
        self.assertNotContains(response, 'Your free trial has ended')

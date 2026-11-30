from django.test import TestCase, Client
from django.contrib.auth.models import User
from apps.core.models import Profile
from apps.tenants.models import Tenant
from apps.salon.models import Transaction
from django.core.exceptions import ObjectDoesNotExist


class FrontendViewTests(TestCase):
    def setUp(self):
        self.client = Client()
        # Create a tenant
        self.tenant = Tenant.objects.create(name="Test Salon", slug="test-salon")
        # Create a user
        self.user = User.objects.create_user(username='test', password='test')
        # Create a profile linking user to tenant
        self.profile = Profile.objects.create(user=self.user, tenant=self.tenant)

    def test_dashboard_redirects_unauthenticated(self):
        """Test that unauthenticated users are redirected to login."""
        response = self.client.get('/dashboard/')
        self.assertEqual(response.status_code, 302)  # Redirect to login

    def test_dashboard_loads_authenticated(self):
        """Test that authenticated users can view the dashboard."""
        self.client.login(username='test', password='test')
        response = self.client.get('/dashboard/')
        self.assertEqual(response.status_code, 200)
        self.assertIn('Dashboard', response.content.decode())

    def test_dashboard_shows_financial_summary(self):
        """Test that dashboard displays income, expenses, and net profit."""
        # Create some transactions
        Transaction.objects.create(
            tenant=self.tenant,
            beautician=self.user,
            transaction_type='INCOME',
            category='Services',
            amount=100.00,
            date='2026-11-29'
        )
        Transaction.objects.create(
            tenant=self.tenant,
            beautician=self.user,
            transaction_type='EXPENSE',
            category='Supplies',
            amount=25.00,
            date='2026-11-29'
        )

        self.client.login(username='test', password='test')
        response = self.client.get('/dashboard/')

        self.assertEqual(response.status_code, 200)
        # Check that the response contains financial data
        content = response.content.decode()
        self.assertIn('Money in', content)
        self.assertIn('Money out', content)
        self.assertIn('Net profit', content)

    def test_dashboard_uses_tenant_context(self):
        """Test that dashboard provides tenant in context."""
        self.client.login(username='test', password='test')
        response = self.client.get('/dashboard/')

        self.assertEqual(response.status_code, 200)
        self.assertIn('tenant', response.context)
        self.assertEqual(response.context['tenant'], self.tenant)

    def test_dashboard_filters_by_tenant(self):
        """Test that dashboard only shows data for the user's tenant."""
        # Create another tenant and transaction
        other_tenant = Tenant.objects.create(name="Other Salon", slug="other-salon")
        other_user = User.objects.create_user(username='other', password='other')
        # Create profile for other user
        other_profile = Profile.objects.create(user=other_user, tenant=other_tenant)

        # Create transactions for both tenants
        Transaction.objects.create(
            tenant=self.tenant,
            beautician=self.user,
            transaction_type='INCOME',
            category='Services',
            amount=100.00,
            date='2026-11-29'
        )
        Transaction.objects.create(
            tenant=other_tenant,
            beautician=other_user,
            transaction_type='INCOME',
            category='Services',
            amount=500.00,
            date='2026-11-29'
        )

        # Login first user and verify they only see their data
        self.client.login(username='test', password='test')
        response = self.client.get('/dashboard/')

        self.assertEqual(response.status_code, 200)
        content = response.content.decode()
        # The dashboard should show 100.00 from first user's tenant
        self.assertIn('100.00', content)
        # The dashboard should NOT show 500.00 from other tenant
        self.assertNotIn('500.00', content)

        # Logout and login as second user
        self.client.logout()
        self.client.login(username='other', password='other')
        response = self.client.get('/dashboard/')

        self.assertEqual(response.status_code, 200)
        content = response.content.decode()
        # Second user should only see their data (500.00)
        self.assertIn('500.00', content)
        # Second user should NOT see first user's data (100.00)
        self.assertNotIn('100.00', content)

    def test_dashboard_denies_user_without_profile(self):
        """Test that users without Profile are denied access."""
        # Create a user without a Profile
        user_without_profile = User.objects.create_user(username='noprofile', password='noprofile')

        self.client.login(username='noprofile', password='noprofile')
        response = self.client.get('/dashboard/')

        # Should get 403 Forbidden, not 500 error
        self.assertEqual(response.status_code, 403)


class AdminBrandingTests(TestCase):
    def test_admin_login_uses_brand_layout(self):
        response = self.client.get('/admin/login/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'auth-split')
        self.assertNotContains(response, 'Django administration')

    def test_admin_logout_uses_brand_layout(self):
        admin_user = User.objects.create_superuser('admin', 'admin@example.com', 'pw')
        self.client.force_login(admin_user)
        response = self.client.get('/admin/logout/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'auth-split')
        self.assertNotContains(response, 'Thanks for spending some quality time')

    def test_admin_index_uses_brand_name(self):
        admin_user = User.objects.create_superuser('admin', 'admin@example.com', 'pw')
        self.client.force_login(admin_user)
        response = self.client.get('/admin/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Beauty Booked Up admin')

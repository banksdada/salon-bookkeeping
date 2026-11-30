from datetime import date

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from apps.payments.test_access import make_account
from apps.salon.models import Expense, Transaction


class LoginTests(TestCase):
    def test_login_page_renders_and_asks_for_email(self):
        response = self.client.get(reverse('login'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '>Email</label>')

    def test_login_redirects_to_dashboard(self):
        _, user = make_account()
        response = self.client.post(
            reverse('login'), {'username': user.username, 'password': 'pw-12345!'})
        self.assertRedirects(
            response, reverse('frontend:dashboard'), fetch_redirect_response=False)

    def test_wrong_password_stays_on_login(self):
        _, user = make_account()
        response = self.client.post(
            reverse('login'), {'username': user.username, 'password': 'nope'})
        self.assertEqual(response.status_code, 200)


class ExpenseIsolationTests(TestCase):
    def test_salon_a_never_sees_salon_b_expenses(self):
        tenant_a, user_a = make_account()
        tenant_b, _ = make_account()
        Expense.objects.create(tenant=tenant_a, category='Own', amount=5,
                               description='Salon A gel polish', date=date.today())
        Expense.objects.create(tenant=tenant_b, category='Other', amount=7,
                               description='Salon B secret supplier', date=date.today())
        self.client.force_login(user_a)
        response = self.client.get(reverse('frontend:expense_list'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Salon A gel polish')
        self.assertNotContains(response, 'Salon B secret supplier')
        self.assertEqual([e.tenant_id for e in response.context['expenses']],
                         [tenant_a.id])


class DashboardIsolationTests(TestCase):
    def _txn(self, tenant, user, description, amount):
        return Transaction.objects.create(
            tenant=tenant, beautician=user, transaction_type='INCOME',
            category='Cut', amount=amount, description=description,
            date=date.today())

    def test_salon_b_transactions_never_on_salon_a_dashboard(self):
        tenant_a, user_a = make_account()
        tenant_b, user_b = make_account()
        self._txn(tenant_a, user_a, 'Salon A balayage', 10)
        self._txn(tenant_b, user_b, 'Salon B secret client', 999)
        self.client.force_login(user_a)
        response = self.client.get(reverse('frontend:dashboard'))
        self.assertEqual(response.status_code, 200)
        recent = list(response.context['recent_transactions'])
        self.assertEqual([t.tenant_id for t in recent], [tenant_a.id])
        self.assertNotContains(response, 'Salon B secret client')
        self.assertEqual(response.context['total_income'], 10)


class DashboardWithoutProfileTests(TestCase):
    """Pins the behaviour that makes DashboardView's None branches dead."""

    def test_user_without_profile_gets_403(self):
        user = User.objects.create_user('np@example.com', 'np@example.com', 'pw-12345!')
        self.client.force_login(user)
        response = self.client.get(reverse('frontend:dashboard'))
        self.assertEqual(response.status_code, 403)

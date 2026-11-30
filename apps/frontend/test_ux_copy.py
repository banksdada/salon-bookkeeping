from datetime import date

from django.urls import reverse

from apps.payments.test_access import make_account
from apps.salon.models import Transaction
from django.test import TestCase


class PlainLanguageTests(TestCase):
    def setUp(self):
        self.tenant, self.user = make_account()
        self.client.force_login(self.user)

    def test_transactions_show_readable_type_not_code(self):
        Transaction.objects.create(
            tenant=self.tenant, beautician=self.user, transaction_type='INCOME',
            category='Appointment', amount=40, date=date.today(), description='Cut',
        )
        response = self.client.get(reverse('frontend:transaction_list'))
        self.assertContains(response, '<td>Income</td>')
        self.assertNotContains(response, '<td>INCOME</td>')

    def test_transactions_empty_state_invites_first_entry(self):
        response = self.client.get(reverse('frontend:transaction_list'))
        self.assertContains(response, 'Add your first transaction')

    def test_reports_page_has_no_developer_command(self):
        response = self.client.get(reverse('reporting:dashboard'))
        self.assertNotContains(response, 'manage.py')

    def test_settings_uses_business_not_tenant(self):
        response = self.client.get(reverse('frontend:settings'))
        self.assertContains(response, 'Business:')
        self.assertNotContains(response, 'Tenant:')

    def test_alert_messages_are_styled(self):
        cancelled_tenant, cancelled_user = make_account(status='canceled')
        self.client.force_login(cancelled_user)
        response = self.client.post(
            reverse('frontend:transaction_create'),
            {'transaction_type': 'INCOME', 'category': 'Appointment', 'amount': '5',
             'description': 'x', 'date': '2026-11-29', 'payment_method': 'Card'},
            follow=True,
        )
        self.assertContains(response, 'alert-danger')
        self.assertNotContains(response, 'alert-error')


class LoginCopyTests(TestCase):
    def test_login_asks_for_email_not_username(self):
        response = self.client.get('/accounts/login/')
        self.assertContains(response, '>Email<')
        self.assertNotContains(response, '>Username<')

    def test_login_links_to_password_reset(self):
        response = self.client.get('/accounts/login/')
        self.assertContains(response, reverse('password_reset'))

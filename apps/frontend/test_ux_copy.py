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


class PaymentAndReportCopyTests(TestCase):
    def setUp(self):
        self.tenant, self.user = make_account()
        self.client.force_login(self.user)

    def test_payment_methods_use_plain_button_label(self):
        response = self.client.get(reverse('payments:method-list'))
        self.assertContains(response, 'Add a card')
        self.assertNotContains(response, 'Add Card')

    def test_empty_card_list_explains_why_to_add_one(self):
        response = self.client.get(reverse('payments:method-list'))
        self.assertContains(response, 'Add a card to subscribe')

    def test_add_card_page_says_who_stores_the_card(self):
        response = self.client.get(reverse('payments:method-create'))
        self.assertContains(response, 'Stripe')
        self.assertContains(response, "You won't be charged until your trial ends")

    def test_margins_page_explains_cost_of_goods(self):
        response = self.client.get(reverse('reporting:margins'))
        self.assertContains(response, 'Cost of goods is the cost of the stock used')

    def test_error_page_offers_a_refresh(self):
        from django.template.loader import render_to_string
        html = render_to_string('500.html')
        self.assertIn('Refresh this page', html)

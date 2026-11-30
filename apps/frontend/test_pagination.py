from datetime import date, timedelta

from django.test import TestCase
from django.urls import reverse

from apps.payments.test_access import make_account
from apps.salon.models import Expense, Transaction


class PaginationTests(TestCase):
    def setUp(self):
        self.tenant, self.user = make_account()
        self.other_tenant, self.other_user = make_account()
        today = date.today()
        for i in range(30):
            Transaction.objects.create(
                tenant=self.tenant, beautician=self.user, transaction_type='INCOME',
                category='Appointment', amount=10, date=today - timedelta(days=i),
                description=f'Mine-{i:02d}',
            )
            Expense.objects.create(
                tenant=self.tenant, category='Supplies', amount=5,
                date=today - timedelta(days=i), description=f'Spend-{i:02d}',
            )
        Transaction.objects.create(
            tenant=self.other_tenant, beautician=self.other_user, transaction_type='INCOME',
            category='Appointment', amount=99, date=today, description='OtherSalonSecret',
        )
        Expense.objects.create(
            tenant=self.other_tenant, category='Supplies', amount=99,
            date=today, description='OtherSalonExpense',
        )
        self.client.force_login(self.user)

    def test_transactions_page_one_has_25(self):
        response = self.client.get(reverse('frontend:transaction_list'))
        self.assertEqual(len(response.context['transactions']), 25)

    def test_transactions_page_two_has_the_rest(self):
        response = self.client.get(reverse('frontend:transaction_list'), {'page': 2})
        self.assertEqual(len(response.context['transactions']), 5)
        self.assertContains(response, 'Mine-29')
        self.assertNotContains(response, 'Mine-00')

    def test_transactions_page_links_render(self):
        url = reverse('frontend:transaction_list')
        first = self.client.get(url)
        self.assertContains(first, 'Page 1 of 2')
        self.assertContains(first, 'href="?page=2"')
        self.assertContains(first, 'Older')
        self.assertNotContains(first, 'Newer')
        second = self.client.get(url, {'page': 2})
        self.assertContains(second, 'Page 2 of 2')
        self.assertContains(second, 'href="?page=1"')
        self.assertContains(second, 'Newer')

    def test_expenses_paginate_with_links(self):
        url = reverse('frontend:expense_list')
        first = self.client.get(url)
        self.assertEqual(len(first.context['expenses']), 25)
        self.assertContains(first, 'Page 1 of 2')
        self.assertContains(first, 'href="?page=2"')
        second = self.client.get(url, {'page': 2})
        self.assertEqual(len(second.context['expenses']), 5)
        self.assertContains(second, 'Newer')

    def test_no_links_when_everything_fits_on_one_page(self):
        self.client.force_login(self.other_user)
        response = self.client.get(reverse('frontend:transaction_list'))
        self.assertNotContains(response, 'Page 1 of')

    def test_other_salons_records_never_appear(self):
        for name in ('transaction_list', 'expense_list'):
            for page in (1, 2):
                response = self.client.get(reverse(f'frontend:{name}'), {'page': page})
                self.assertNotContains(response, 'OtherSalon')

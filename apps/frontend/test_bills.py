from datetime import date
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from apps.payments.test_access import make_account
from apps.reporting.utils import income_expense_totals
from apps.salon.models import Bill, Expense


def make_bill(tenant, amount='120.00', due=date(2026, 12, 1), **extra):
    return Bill.objects.create(tenant=tenant, supplier='Salon Supplies Ltd', description='Gel polish',
                               category='Products & consumables', amount=Decimal(amount), bill_date=date(2026, 11, 1),
                               due_date=due, **extra)


class BillTests(TestCase):
    def setUp(self):
        self.tenant, self.user = make_account()
        self.client.force_login(self.user)

    def test_adding_a_bill_does_not_create_an_expense(self):
        self.client.post(reverse('frontend:bill_create'), {
            'supplier': 'Salon Supplies Ltd', 'description': 'Gel polish', 'category': 'Products & consumables',
            'amount': '120.00', 'bill_date': '2026-11-01', 'due_date': '2026-12-01'})
        self.assertTrue(Bill.objects.filter(tenant=self.tenant, status='UNPAID').exists())
        self.assertFalse(Expense.objects.filter(tenant=self.tenant).exists())

    def test_a_zero_amount_bill_is_refused(self):
        self.client.post(reverse('frontend:bill_create'), {
            'supplier': 'X', 'category': 'Products & consumables', 'amount': '0',
            'bill_date': '2026-11-01'})
        self.assertFalse(Bill.objects.filter(tenant=self.tenant).exists())

    def test_marking_paid_creates_one_expense(self):
        bill = make_bill(self.tenant)
        self.client.post(reverse('frontend:bill_pay', args=[bill.pk]), {'paid_date': '2026-11-28'})
        bill.refresh_from_db()
        expense = Expense.objects.get(tenant=self.tenant)
        self.assertEqual((bill.status, bill.paid_date, bill.expense_id),
                         ('PAID', date(2026, 11, 28), expense.pk))
        self.assertEqual((expense.amount, expense.category, expense.date),
                         (Decimal('120.00'), 'Products & consumables', date(2026, 11, 28)))

    def test_paying_twice_does_not_create_a_second_expense(self):
        bill = make_bill(self.tenant)
        self.client.post(reverse('frontend:bill_pay', args=[bill.pk]), {'paid_date': '2026-11-28'})
        self.client.post(reverse('frontend:bill_pay', args=[bill.pk]), {'paid_date': '2026-11-29'})
        self.assertEqual(Expense.objects.filter(tenant=self.tenant).count(), 1)

    def test_expenses_are_counted_once_after_payment(self):
        bill = make_bill(self.tenant)
        self.client.post(reverse('frontend:bill_pay', args=[bill.pk]), {'paid_date': '2026-11-28'})
        _, expenses = income_expense_totals(self.tenant, date(2026, 11, 1), date(2026, 11, 30))
        self.assertEqual(expenses, Decimal('120.00'))

    def test_an_unpaid_bill_is_not_counted_as_an_expense(self):
        make_bill(self.tenant)
        _, expenses = income_expense_totals(self.tenant, date(2026, 11, 1), date(2026, 11, 30))
        self.assertEqual(expenses, Decimal('0.00'))

    def test_overdue_unpaid_bills_are_flagged(self):
        make_bill(self.tenant, due=date(2020, 1, 1))
        response = self.client.get(reverse('frontend:bill_list'))
        self.assertContains(response, 'Overdue')

    def test_unpaid_bill_can_be_deleted(self):
        bill = make_bill(self.tenant)
        self.client.post(reverse('frontend:bill_delete', args=[bill.pk]))
        self.assertFalse(Bill.objects.filter(pk=bill.pk).exists())

    def test_paid_bill_cannot_be_deleted(self):
        bill = make_bill(self.tenant)
        self.client.post(reverse('frontend:bill_pay', args=[bill.pk]), {'paid_date': '2026-11-28'})
        self.client.post(reverse('frontend:bill_delete', args=[bill.pk]))
        self.assertTrue(Bill.objects.filter(pk=bill.pk).exists())

    def test_another_salons_bill_cannot_be_paid(self):
        other_tenant, _ = make_account()
        bill = make_bill(other_tenant)
        response = self.client.post(reverse('frontend:bill_pay', args=[bill.pk]), {'paid_date': '2026-11-28'})
        self.assertEqual(response.status_code, 404)
        self.assertFalse(Expense.objects.filter(tenant=self.tenant).exists())

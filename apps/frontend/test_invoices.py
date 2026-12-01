from datetime import date
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from apps.payments.test_access import make_account
from apps.reporting.utils import income_expense_totals
from apps.salon.models import ClientInvoice, Transaction, TransactionType


def line_post(*lines):
    data = {'client_name': 'Jane Client', 'client_email': 'jane@example.com',
            'issue_date': '2026-11-30', 'due_date': '2026-12-14',
            'lines-TOTAL_FORMS': str(len(lines)), 'lines-INITIAL_FORMS': '0',
            'lines-MIN_NUM_FORMS': '0', 'lines-MAX_NUM_FORMS': '1000'}
    for i, (description, amount) in enumerate(lines):
        data[f'lines-{i}-description'] = description
        data[f'lines-{i}-amount'] = amount
    return data


def make_invoice(tenant, number_lines=(('Colour', '60.00'), ('Cut', '25.00')), **extra):
    invoice = ClientInvoice.objects.create(tenant=tenant, number=ClientInvoice.next_number(tenant),
                                     client_name='Jane Client', issue_date=date(2026, 11, 30),
                                     due_date=date(2026, 12, 14), **extra)
    for description, amount in number_lines:
        invoice.lines.create(description=description, amount=Decimal(amount))
    return invoice


class InvoiceTests(TestCase):
    def setUp(self):
        self.tenant, self.user = make_account()
        self.client.force_login(self.user)

    def test_creating_an_invoice_numbers_it_and_totals_its_lines(self):
        self.client.post(reverse('frontend:invoice_create'), line_post(('Colour', '60.00'), ('Cut', '25.00')))
        invoice = ClientInvoice.objects.get(tenant=self.tenant)
        self.assertEqual((invoice.number, invoice.total, invoice.status),
                         (1, Decimal('85.00'), 'UNPAID'))

    def test_numbers_count_up_per_salon(self):
        make_invoice(self.tenant)
        other_tenant, _ = make_account()
        make_invoice(other_tenant)
        self.client.post(reverse('frontend:invoice_create'), line_post(('Trim', '10.00')))
        self.assertEqual(sorted(ClientInvoice.objects.filter(tenant=self.tenant).values_list('number', flat=True)),
                         [1, 2])
        self.assertEqual(ClientInvoice.objects.get(tenant=other_tenant).number, 1)

    def test_an_invoice_without_lines_is_refused(self):
        self.client.post(reverse('frontend:invoice_create'), line_post())
        self.assertFalse(ClientInvoice.objects.filter(tenant=self.tenant).exists())

    def test_a_zero_amount_line_is_refused(self):
        self.client.post(reverse('frontend:invoice_create'), line_post(('Trim', '0')))
        self.assertFalse(ClientInvoice.objects.filter(tenant=self.tenant).exists())

    def test_creating_an_invoice_does_not_record_income(self):
        self.client.post(reverse('frontend:invoice_create'), line_post(('Colour', '60.00')))
        self.assertFalse(Transaction.objects.filter(tenant=self.tenant).exists())

    def test_marking_paid_records_one_income_transaction(self):
        invoice = make_invoice(self.tenant)
        self.client.post(reverse('frontend:invoice_pay', args=[invoice.pk]), {'paid_date': '2026-12-01'})
        invoice.refresh_from_db()
        txn = Transaction.objects.get(tenant=self.tenant)
        self.assertEqual((invoice.status, invoice.transaction_id),
                         ('PAID', txn.pk))
        self.assertEqual((txn.transaction_type, txn.amount, txn.date, txn.beautician),
                         (TransactionType.INCOME, Decimal('85.00'), date(2026, 12, 1), self.user))

    def test_paying_twice_does_not_record_income_twice(self):
        invoice = make_invoice(self.tenant)
        self.client.post(reverse('frontend:invoice_pay', args=[invoice.pk]), {'paid_date': '2026-12-01'})
        self.client.post(reverse('frontend:invoice_pay', args=[invoice.pk]), {'paid_date': '2026-12-02'})
        self.assertEqual(Transaction.objects.filter(tenant=self.tenant).count(), 1)

    def test_paid_income_is_counted_in_reports(self):
        invoice = make_invoice(self.tenant)
        self.client.post(reverse('frontend:invoice_pay', args=[invoice.pk]), {'paid_date': '2026-12-01'})
        income, _ = income_expense_totals(self.tenant, date(2026, 12, 1), date(2026, 12, 31))
        self.assertEqual(income, Decimal('85.00'))

    def test_an_unpaid_invoice_is_not_income(self):
        make_invoice(self.tenant)
        income, _ = income_expense_totals(self.tenant, date(2026, 11, 1), date(2026, 12, 31))
        self.assertEqual(income, Decimal('0.00'))

    def test_unpaid_invoice_can_be_deleted(self):
        invoice = make_invoice(self.tenant)
        self.client.post(reverse('frontend:invoice_delete', args=[invoice.pk]))
        self.assertFalse(ClientInvoice.objects.filter(pk=invoice.pk).exists())

    def test_paid_invoice_cannot_be_deleted(self):
        invoice = make_invoice(self.tenant)
        self.client.post(reverse('frontend:invoice_pay', args=[invoice.pk]), {'paid_date': '2026-12-01'})
        self.client.post(reverse('frontend:invoice_delete', args=[invoice.pk]))
        self.assertTrue(ClientInvoice.objects.filter(pk=invoice.pk).exists())

    def test_printable_page_shows_number_client_lines_and_total(self):
        invoice = make_invoice(self.tenant)
        response = self.client.get(reverse('frontend:invoice_print', args=[invoice.pk]))
        self.assertContains(response, 'INV-0001')
        self.assertContains(response, 'Jane Client')
        self.assertContains(response, 'Colour')
        self.assertContains(response, '85.00')

    def test_another_salons_invoice_cannot_be_paid_or_printed(self):
        other_tenant, _ = make_account()
        invoice = make_invoice(other_tenant)
        pay = self.client.post(reverse('frontend:invoice_pay', args=[invoice.pk]), {'paid_date': '2026-12-01'})
        view = self.client.get(reverse('frontend:invoice_print', args=[invoice.pk]))
        self.assertEqual((pay.status_code, view.status_code), (404, 404))
        self.assertFalse(Transaction.objects.filter(tenant=self.tenant).exists())


class InvoiceFormUsabilityTests(TestCase):
    def setUp(self):
        self.tenant, self.user = make_account()
        self.client.force_login(self.user)

    def test_form_uses_plain_english_labels_and_help(self):
        response = self.client.get(reverse('frontend:invoice_create'))
        self.assertContains(response, 'Client&#x27;s name')
        self.assertContains(response, 'Date issued')
        self.assertContains(response, 'Payment due by')
        self.assertContains(response, "What it's for")
        self.assertContains(response, 'Amount (£)')
        self.assertContains(response, 'Leave blank if you have not agreed a due date')

    def test_form_starts_with_today_as_the_issue_date(self):
        from django.utils import timezone
        response = self.client.get(reverse('frontend:invoice_create'))
        self.assertContains(response, timezone.now().date().isoformat())

    def test_a_running_total_is_shown_on_the_form(self):
        response = self.client.get(reverse('frontend:invoice_create'))
        self.assertContains(response, 'id="invoice-total"')

    def test_errors_are_explained_on_the_page(self):
        response = self.client.post(reverse('frontend:invoice_create'), line_post(('Trim', '0')))
        self.assertContains(response, 'The amount must be more than £0.')

    def test_a_line_missing_its_amount_says_so(self):
        response = self.client.post(reverse('frontend:invoice_create'), line_post(('Trim', '')))
        self.assertContains(response, 'Please enter an amount for this line.')

    def test_missing_client_name_is_explained(self):
        data = line_post(('Trim', '10.00'))
        data['client_name'] = ''
        response = self.client.post(reverse('frontend:invoice_create'), data)
        self.assertContains(response, 'Please enter the client&#x27;s name.')

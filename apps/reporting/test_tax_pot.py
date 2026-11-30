from datetime import date
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from apps.payments.test_access import make_account
from apps.reporting.tax import (
    tax_entries, tax_totals, tax_year_bounds, tax_year_choices, tax_year_for,
)
from apps.reporting.utils import income_expense_totals
from apps.salon.exports import export_csv
from apps.salon.models import Transaction, TransactionType
from apps.salon.services import calculate_totals

MAY = date(2026, 5, 10)
JUNE = date(2026, 6, 1)


def make_txn(tenant, user, kind, amount, on, **extra):
    extra.setdefault('category', 'Treatments')
    return Transaction.objects.create(
        tenant=tenant, beautician=user, transaction_type=kind,
        amount=Decimal(amount), date=on, **extra)


class TaxYearTests(TestCase):
    def test_tax_year_starts_on_6_april(self):
        self.assertEqual(tax_year_for(date(2026, 4, 5)), '2025-26')
        self.assertEqual(tax_year_for(date(2026, 4, 6)), '2026-27')

    def test_tax_year_runs_to_5_april(self):
        self.assertEqual(tax_year_bounds('2026-27'), (date(2026, 4, 6), date(2027, 4, 5)))

    def test_choices_include_the_current_tax_year(self):
        values = [value for value, _ in tax_year_choices(today=date(2026, 11, 30))]
        self.assertIn('2026-27', values)

    def test_the_two_tax_types_exist(self):
        self.assertEqual(TransactionType.TAX_SET_ASIDE, 'TAX_SET_ASIDE')
        self.assertEqual(TransactionType.TAX_PAID_HMRC, 'TAX_PAID_HMRC')


class TaxPotFormTests(TestCase):
    def setUp(self):
        self.tenant, self.user = make_account()
        self.client.force_login(self.user)

    def post_pot(self, **data):
        payload = {'date': '2026-05-10', 'amount': '200.00', 'kind': 'SET_ASIDE',
                   'tax_year': '2026-27', 'note': 'Savings account'}
        payload.update(data)
        return self.client.post(reverse('reporting:tax_pot_add'), payload)

    def test_set_aside_is_saved_as_its_own_type(self):
        response = self.post_pot()
        self.assertEqual(response.status_code, 302)
        txn = Transaction.objects.get(tenant=self.tenant)
        self.assertEqual(txn.transaction_type, 'TAX_SET_ASIDE')
        self.assertEqual(txn.tax_year, '2026-27')
        self.assertEqual(txn.amount, Decimal('200.00'))
        self.assertEqual(txn.description, 'Savings account')
        self.assertEqual(txn.category, '')

    def test_paid_to_hmrc_is_saved_as_its_own_type(self):
        self.post_pot(kind='PAID', amount='50.00')
        self.assertEqual(Transaction.objects.get(tenant=self.tenant).transaction_type, 'TAX_PAID_HMRC')

    def test_zero_amount_is_refused(self):
        response = self.post_pot(amount='0')
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Transaction.objects.filter(tenant=self.tenant).exists())

    def test_tax_year_is_worked_out_from_the_date_when_left_blank(self):
        self.post_pot(tax_year='')
        self.assertEqual(Transaction.objects.get(tenant=self.tenant).tax_year, '2026-27')

    def test_success_message_is_shown(self):
        response = self.client.post(
            reverse('reporting:tax_pot_add'),
            {'date': '2026-05-10', 'amount': '200.00', 'kind': 'SET_ASIDE', 'tax_year': '2026-27'},
            follow=True)
        self.assertContains(response, '£200.00 added to your tax pot')


class TaxSummaryTests(TestCase):
    def setUp(self):
        self.tenant, self.user = make_account()
        make_txn(self.tenant, self.user, 'INCOME', '1000.00', MAY)
        make_txn(self.tenant, self.user, 'EXPENSE', '200.00', MAY, category='Rent')
        make_txn(self.tenant, self.user, 'TAX_SET_ASIDE', '100.00', JUNE, tax_year='2026-27')
        make_txn(self.tenant, self.user, 'TAX_PAID_HMRC', '50.00', JUNE, tax_year='2026-27')

    def test_tax_entries_do_not_change_income_or_expenses(self):
        income, expenses = income_expense_totals(self.tenant, date(2026, 4, 6), date(2027, 4, 5))
        self.assertEqual(income, Decimal('1000.00'))
        self.assertEqual(expenses, Decimal('200.00'))

    def test_summary_figures_for_the_tax_year(self):
        totals = tax_totals(self.tenant, '2026-27')
        self.assertEqual(totals['profit'], Decimal('800.00'))
        self.assertEqual(totals['suggested'], Decimal('160.00'))
        self.assertEqual(totals['set_aside'], Decimal('100.00'))
        self.assertEqual(totals['paid'], Decimal('50.00'))
        self.assertEqual(totals['still_to_set_aside'], Decimal('60.00'))

    def test_still_to_put_aside_is_never_below_zero(self):
        make_txn(self.tenant, self.user, 'TAX_SET_ASIDE', '500.00', JUNE, tax_year='2026-27')
        self.assertEqual(tax_totals(self.tenant, '2026-27')['still_to_set_aside'], Decimal('0.00'))

    def test_the_profit_and_loss_totals_ignore_tax_entries(self):
        totals = calculate_totals(self.tenant, self.user, date(2026, 4, 6), date(2027, 4, 5))
        self.assertEqual(totals['income'], Decimal('1000.00'))
        self.assertEqual(totals['expenses'], Decimal('200.00'))

    def test_another_salons_tax_entries_are_ignored(self):
        other_tenant, other_user = make_account()
        make_txn(other_tenant, other_user, 'TAX_SET_ASIDE', '999.00', JUNE, tax_year='2026-27')
        self.assertEqual(tax_totals(self.tenant, '2026-27')['set_aside'], Decimal('100.00'))

    def test_entries_list_is_newest_first(self):
        make_txn(self.tenant, self.user, 'TAX_PAID_HMRC', '10.00', date(2026, 9, 1), tax_year='2026-27')
        dates = [entry.date for entry in tax_entries(self.tenant, '2026-27')]
        self.assertEqual(dates, sorted(dates, reverse=True))

    def test_csv_labels_tax_entries_as_their_own_type(self):
        csv_bytes = export_csv(self.tenant, self.user, date(2026, 4, 6), date(2027, 4, 5))
        self.assertIn(b'TAX_SET_ASIDE', csv_bytes)
        self.assertIn(b'TAX_PAID_HMRC', csv_bytes)

    def test_csv_shows_no_minus_sign_on_tax_or_drawings_rows(self):
        make_txn(self.tenant, self.user, 'DRAWINGS', '30.00', JUNE, category="Owner's drawings")
        csv_text = export_csv(self.tenant, self.user, date(2026, 4, 6), date(2027, 4, 5)).decode()
        rows = {line.split(',')[2]: line.split(',')[-1] for line in csv_text.strip().splitlines()[1:]}
        self.assertEqual(rows['TAX_SET_ASIDE'], '100.00')
        self.assertEqual(rows['TAX_PAID_HMRC'], '50.00')
        self.assertEqual(rows['DRAWINGS'], '30.00')
        self.assertEqual(rows['EXPENSE'], '-200.00')


class TaxPlanningPageTests(TestCase):
    def setUp(self):
        self.tenant, self.user = make_account()
        self.client.force_login(self.user)
        make_txn(self.tenant, self.user, 'INCOME', '1000.00', MAY)
        make_txn(self.tenant, self.user, 'TAX_SET_ASIDE', '100.00', JUNE, tax_year='2026-27')

    def test_page_shows_the_figures_for_the_chosen_year(self):
        response = self.client.get(reverse('reporting:tax_planning'), {'tax_year': '2026-27'})
        self.assertContains(response, 'Suggested to set aside')
        self.assertContains(response, '£200.00')
        self.assertContains(response, 'Still to put aside')

    def test_page_lists_monthly_tax_figures(self):
        response = self.client.get(reverse('reporting:tax_planning'), {'tax_year': '2026-27'})
        self.assertContains(response, '2026-06')


class TaxEntryEditDeleteTests(TestCase):
    def setUp(self):
        self.tenant, self.user = make_account()
        self.client.force_login(self.user)
        self.entry = make_txn(self.tenant, self.user, 'TAX_SET_ASIDE', '100.00', JUNE, tax_year='2026-27')

    def test_edit_changes_the_entry(self):
        response = self.client.post(
            reverse('reporting:tax_entry_edit', args=[self.entry.pk]),
            {'date': '2026-06-01', 'amount': '150.00', 'kind': 'PAID', 'tax_year': '2026-27', 'note': ''})
        self.assertEqual(response.status_code, 302)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.transaction_type, 'TAX_PAID_HMRC')
        self.assertEqual(self.entry.amount, Decimal('150.00'))

    def test_delete_is_a_soft_delete(self):
        self.client.post(reverse('reporting:tax_entry_delete', args=[self.entry.pk]))
        self.assertFalse(Transaction.objects.filter(pk=self.entry.pk).exists())
        self.assertTrue(Transaction.all_objects.get(pk=self.entry.pk).is_deleted)

    def test_another_salons_entry_cannot_be_edited(self):
        other_tenant, other_user = make_account()
        foreign = make_txn(other_tenant, other_user, 'TAX_SET_ASIDE', '10.00', JUNE, tax_year='2026-27')
        response = self.client.get(reverse('reporting:tax_entry_edit', args=[foreign.pk]))
        self.assertEqual(response.status_code, 404)

    def test_a_normal_income_line_cannot_be_edited_here(self):
        income = make_txn(self.tenant, self.user, 'INCOME', '20.00', JUNE)
        response = self.client.get(reverse('reporting:tax_entry_edit', args=[income.pk]))
        self.assertEqual(response.status_code, 404)


class AddTransactionTaxTests(TestCase):
    def setUp(self):
        self.tenant, self.user = make_account()
        self.client.force_login(self.user)

    def test_tax_types_are_offered_on_the_add_transaction_form(self):
        response = self.client.get(reverse('frontend:transaction_create'))
        self.assertContains(response, 'Tax set-aside')
        self.assertContains(response, 'Tax paid to HMRC')

    def test_tax_type_saves_with_a_tax_year_and_no_expense_category(self):
        response = self.client.post(reverse('frontend:transaction_create'), {
            'transaction_type': 'TAX_SET_ASIDE', 'amount': '75.00', 'date': '2026-05-10',
            'tax_year': '2026-27', 'description': ''})
        self.assertEqual(response.status_code, 302)
        txn = Transaction.objects.get(tenant=self.tenant)
        self.assertEqual((txn.transaction_type, txn.tax_year, txn.category), ('TAX_SET_ASIDE', '2026-27', ''))

    def test_a_tax_entry_from_the_form_shows_on_the_tax_page(self):
        self.client.post(reverse('frontend:transaction_create'), {
            'transaction_type': 'TAX_SET_ASIDE', 'amount': '75.00', 'date': '2026-05-10',
            'tax_year': '2026-27', 'description': ''})
        response = self.client.get(reverse('reporting:tax_planning'), {'tax_year': '2026-27'})
        self.assertContains(response, '£75.00')


class DashboardTaxPotTests(TestCase):
    def setUp(self):
        self.tenant, self.user = make_account()
        self.client.force_login(self.user)

    def test_dashboard_shows_the_tax_pot(self):
        response = self.client.get(reverse('frontend:dashboard'))
        self.assertContains(response, 'Tax pot')
        self.assertContains(response, 'set aside of')

    def test_old_label_is_gone(self):
        response = self.client.get(reverse('frontend:dashboard'))
        self.assertNotContains(response, 'Set aside for tax this month')

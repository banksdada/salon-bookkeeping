from datetime import date
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from apps.payments.test_access import make_account
from apps.reporting.utils import income_expense_totals
from apps.salon.models import Expense, Staff

PAYDAY = date(2026, 11, 28)


def make_staff(tenant, name='Priya', **extra):
    extra.setdefault('role', 'Lash technician')
    extra.setdefault('employment_type', 'EMPLOYED')
    return Staff.objects.create(tenant=tenant, name=name, **extra)


class PaydayTests(TestCase):
    def setUp(self):
        self.tenant, self.user = make_account()
        self.client.force_login(self.user)
        self.priya = make_staff(self.tenant)

    def post_payday(self, staff=None, **data):
        payload = {'staff': str((staff or self.priya).pk), 'date': '2026-11-28',
                   'gross_pay': '1000.00', 'employer_ni': '138.20', 'pension': '50.00',
                   'description': ''}
        payload.update(data)
        return self.client.post(reverse('frontend:staff_payday'), payload)

    def test_one_expense_per_amount_linked_to_the_staff_member(self):
        response = self.post_payday()
        self.assertEqual(response.status_code, 302)
        expenses = Expense.objects.filter(tenant=self.tenant).order_by('staff_cost_part')
        self.assertEqual(
            [(e.staff_cost_part, e.amount, e.category, e.staff_id) for e in expenses],
            [('EMPLOYER_NI', Decimal('138.20'), 'Staff wages', self.priya.pk),
             ('PENSION', Decimal('50.00'), 'Staff wages', self.priya.pk),
             ('WAGES', Decimal('1000.00'), 'Staff wages', self.priya.pk)])

    def test_a_zero_part_is_not_recorded(self):
        self.post_payday(pension='0')
        self.assertEqual(Expense.objects.filter(tenant=self.tenant).count(), 2)

    def test_no_amounts_is_refused(self):
        response = self.post_payday(gross_pay='0', employer_ni='0', pension='0')
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Expense.objects.filter(tenant=self.tenant).exists())

    def test_take_home_pay_is_not_a_field_and_nothing_is_counted_twice(self):
        from apps.frontend.staff_forms import StaffPaydayForm
        self.assertNotIn('take_home', StaffPaydayForm(tenant=self.tenant).fields)
        self.post_payday()
        income, expenses = income_expense_totals(self.tenant, date(2026, 11, 1), date(2026, 11, 30))
        self.assertEqual(expenses, Decimal('1188.20'))

    def test_an_inactive_staff_member_cannot_be_paid(self):
        self.priya.is_active = False
        self.priya.save()
        response = self.post_payday()
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Expense.objects.filter(tenant=self.tenant).exists())

    def test_another_salons_staff_cannot_be_paid(self):
        other_tenant, _ = make_account()
        foreign = make_staff(other_tenant, name='Other')
        response = self.post_payday(staff=foreign)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Expense.objects.filter(tenant=self.tenant).exists())


class StaffManagementTests(TestCase):
    def setUp(self):
        self.tenant, self.user = make_account()
        self.client.force_login(self.user)

    def test_create_and_list_staff(self):
        self.client.post(reverse('frontend:staff_create'), {
            'name': 'Sam', 'role': 'Nail technician', 'employment_type': 'EMPLOYED', 'is_active': 'on'})
        self.assertTrue(Staff.objects.filter(tenant=self.tenant, name='Sam').exists())
        self.assertContains(self.client.get(reverse('frontend:staff_list')), 'Sam')

    def test_deactivating_hides_staff_from_payday_choices(self):
        priya = make_staff(self.tenant)
        self.client.post(reverse('frontend:staff_edit', args=[priya.pk]), {
            'name': 'Priya', 'role': 'Lash technician', 'employment_type': 'EMPLOYED'})
        priya.refresh_from_db()
        self.assertFalse(priya.is_active)
        response = self.client.get(reverse('frontend:staff_payday'))
        self.assertNotContains(response, 'Priya')

    def test_staff_with_paydays_cannot_be_deleted(self):
        priya = make_staff(self.tenant)
        Expense.objects.create(tenant=self.tenant, category='Staff wages', amount=Decimal('100.00'),
                               date=PAYDAY, staff=priya, staff_cost_part='WAGES')
        self.client.post(reverse('frontend:staff_delete', args=[priya.pk]))
        self.assertTrue(Staff.objects.filter(pk=priya.pk).exists())

    def test_staff_without_paydays_can_be_deleted(self):
        priya = make_staff(self.tenant)
        self.client.post(reverse('frontend:staff_delete', args=[priya.pk]))
        self.assertFalse(Staff.objects.filter(pk=priya.pk).exists())

    def test_another_salons_staff_cannot_be_edited(self):
        other_tenant, _ = make_account()
        foreign = make_staff(other_tenant, name='Other')
        response = self.client.get(reverse('frontend:staff_edit', args=[foreign.pk]))
        self.assertEqual(response.status_code, 404)

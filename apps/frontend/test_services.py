import json
from datetime import date
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from apps.payments.test_access import make_account
from apps.salon.catalogue import DEFAULT_GROUPS, STARTER_SERVICES, create_default_catalogue
from apps.salon.models import Service, ServiceGroup, Transaction, TransactionService

TODAY = '2026-11-20'


def make_service(tenant, name, group_name='Lashes', price='30.00', **extra):
    group, _ = ServiceGroup.objects.get_or_create(tenant=tenant, name=group_name)
    return Service.objects.create(tenant=tenant, name=name, group=group, price=Decimal(price), **extra)


class CatalogueTests(TestCase):
    def setUp(self):
        self.tenant, _ = make_account()

    def test_new_salon_gets_the_default_groups(self):
        create_default_catalogue(self.tenant)
        names = ServiceGroup.objects.filter(tenant=self.tenant).values_list('name', flat=True)
        self.assertEqual(sorted(names), sorted(DEFAULT_GROUPS))

    def test_starter_services_are_created_at_zero(self):
        create_default_catalogue(self.tenant)
        services = Service.objects.filter(tenant=self.tenant)
        self.assertEqual(services.count(), len(STARTER_SERVICES))
        self.assertTrue(all(s.price == Decimal('0.00') for s in services))

    def test_running_it_twice_does_not_duplicate(self):
        create_default_catalogue(self.tenant)
        create_default_catalogue(self.tenant)
        self.assertEqual(Service.objects.filter(tenant=self.tenant).count(), len(STARTER_SERVICES))


class ServiceEditingTests(TestCase):
    def setUp(self):
        self.tenant, self.user = make_account()
        self.client.force_login(self.user)
        self.classic = make_service(self.tenant, 'Classic lash infill', sort_order=1)
        self.brow = make_service(self.tenant, 'Brow tint', group_name='Brows', sort_order=2)
        other_tenant, _ = make_account()
        self.secret = make_service(other_tenant, 'Secret lash service')

    def test_list_shows_only_this_salons_services(self):
        response = self.client.get(reverse('frontend:service_list'))
        self.assertContains(response, 'Classic lash infill')
        self.assertNotContains(response, 'Secret lash service')

    def test_duplicate_makes_a_copy_called_copy(self):
        self.client.post(reverse('frontend:service_duplicate', args=[self.classic.pk]))
        self.assertTrue(Service.objects.filter(tenant=self.tenant, name='Classic lash infill (copy)').exists())

    def test_hiding_keeps_the_service_but_takes_it_off_the_booking_list(self):
        self.client.post(reverse('frontend:service_toggle', args=[self.classic.pk]))
        self.classic.refresh_from_db()
        self.assertFalse(self.classic.active)
        response = self.client.get(reverse('frontend:transaction_create'))
        names = [option['name'] for option in response.context['service_options']]
        self.assertNotIn('Classic lash infill', names)
        self.assertIn('Brow tint', names)

    def test_move_down_swaps_the_order(self):
        self.client.post(reverse('frontend:service_move', args=[self.classic.pk, 'down']))
        self.classic.refresh_from_db()
        self.brow.refresh_from_db()
        self.assertGreater(self.classic.sort_order, self.brow.sort_order)

    def test_delete_is_refused_once_a_booking_uses_the_service(self):
        txn = Transaction.objects.create(tenant=self.tenant, beautician=self.user, transaction_type='INCOME',
                                         category='Lashes', amount=Decimal('30.00'), date=TODAY)
        TransactionService.objects.create(tenant=self.tenant, transaction=txn, service=self.classic,
                                          service_name=self.classic.name, group_name='Lashes',
                                          price_charged=Decimal('30.00'))
        self.client.post(reverse('frontend:service_delete', args=[self.classic.pk]))
        self.assertTrue(Service.objects.filter(pk=self.classic.pk).exists())

    def test_delete_works_when_never_used(self):
        self.client.post(reverse('frontend:service_delete', args=[self.brow.pk]))
        self.assertFalse(Service.objects.filter(pk=self.brow.pk).exists())

    def test_cannot_put_a_service_in_another_salons_group(self):
        other_tenant, _ = make_account()
        foreign_group = ServiceGroup.objects.create(tenant=other_tenant, name='Their group')
        response = self.client.post(reverse('frontend:service_create'), {
            'name': 'Sneaky', 'group': foreign_group.pk, 'price': '10', 'duration_minutes': '',
            'deposit': '', 'colour': '', 'active': 'on'})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Service.objects.filter(name='Sneaky').exists())

    def test_quick_create_returns_the_new_service(self):
        group = ServiceGroup.objects.get(tenant=self.tenant, name='Lashes')
        response = self.client.post(reverse('frontend:service_quick_create'), {
            'name': 'Lash lift', 'group': group.pk, 'price': '45.00'})
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['name'], 'Lash lift')
        self.assertEqual(data['price'], '45.00')

    def test_quick_create_refuses_a_missing_name(self):
        group = ServiceGroup.objects.get(tenant=self.tenant, name='Lashes')
        response = self.client.post(reverse('frontend:service_quick_create'), {'name': '', 'group': group.pk, 'price': '1'})
        self.assertEqual(response.status_code, 400)


class IncomeWithServicesTests(TestCase):
    def setUp(self):
        self.tenant, self.user = make_account()
        self.client.force_login(self.user)
        self.infill = make_service(self.tenant, 'Lash infill', price='35.00', sort_order=1)
        self.tint = make_service(self.tenant, 'Brow tint', group_name='Brows', price='12.00', sort_order=2)

    def post_income(self, lines, service_type='INCOME', **extra):
        data = {'transaction_type': service_type, 'category': 'Treatments', 'amount': '',
                'date': TODAY, 'description': '',
                'service': [str(s.pk) for s, _ in lines], 'service_price': [p for _, p in lines]}
        data.update(extra)
        return self.client.post(reverse('frontend:transaction_create'), data)

    def test_two_services_make_one_income_record_with_the_total_and_a_line_each(self):
        response = self.post_income([(self.infill, '35.00'), (self.tint, '12.00')])
        self.assertEqual(response.status_code, 302)
        txn = Transaction.objects.get(tenant=self.tenant)
        self.assertEqual(txn.amount, Decimal('47.00'))
        self.assertEqual(txn.service_lines.count(), 2)

    def test_a_price_for_this_booking_can_differ_from_the_saved_price(self):
        self.post_income([(self.infill, '30.00')])
        line = TransactionService.objects.get(tenant=self.tenant)
        self.assertEqual(line.price_charged, Decimal('30.00'))
        self.infill.refresh_from_db()
        self.assertEqual(self.infill.price, Decimal('35.00'))

    def test_a_service_from_another_salon_is_refused(self):
        other_tenant, _ = make_account()
        foreign = make_service(other_tenant, 'Their service')
        response = self.post_income([(foreign, '20.00')])
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Transaction.objects.filter(tenant=self.tenant).exists())

    def test_a_hidden_service_cannot_be_added_to_a_new_booking(self):
        self.infill.active = False
        self.infill.save()
        response = self.post_income([(self.infill, '35.00')])
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Transaction.objects.filter(tenant=self.tenant).exists())

    def test_changing_a_service_later_leaves_the_old_booking_alone(self):
        self.post_income([(self.infill, '35.00')])
        self.infill.name = 'Renamed infill'
        self.infill.group = ServiceGroup.objects.get(tenant=self.tenant, name='Brows')
        self.infill.save()
        line = TransactionService.objects.get(tenant=self.tenant)
        self.assertEqual(line.service_name, 'Lash infill')
        self.assertEqual(line.group_name, 'Lashes')
        self.assertEqual(line.price_charged, Decimal('35.00'))

    def test_deposit_type_does_not_create_service_lines(self):
        self.post_income([(self.infill, '10.00')], service_type='DEPOSIT', amount='10.00')
        self.assertEqual(TransactionService.objects.filter(tenant=self.tenant).count(), 0)

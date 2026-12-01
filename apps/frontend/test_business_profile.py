from datetime import date
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from apps.payments.test_access import make_account
from apps.salon.models import BusinessProfile, ClientInvoice


def make_invoice(tenant, **extra):
    invoice = ClientInvoice.objects.create(tenant=tenant, number=ClientInvoice.next_number(tenant),
                                           client_name='Jane Client', issue_date=date(2026, 12, 1),
                                           due_date=date(2026, 12, 5), **extra)
    invoice.lines.create(description='Colour', amount=Decimal('60.00'))
    return invoice


class BusinessProfileTests(TestCase):
    def setUp(self):
        self.tenant, self.user = make_account()
        self.tenant.name = 'Kukulaja Hair Studio'
        self.tenant.save()
        self.client.force_login(self.user)

    def test_saving_the_profile_stores_the_business_details(self):
        self.client.post(reverse('frontend:business_profile'), {
            'business_name': 'Kukulaja Hair Studio', 'address': '12 High Street\nWigan WN1 1AA',
            'phone': '01234 567890', 'email': 'hello@kukulaja.example',
            'invoice_prefix': 'KHS', 'bank_details': 'Sort 12-34-56  Acc 12345678'})
        profile = BusinessProfile.objects.get(tenant=self.tenant)
        self.assertEqual((profile.business_name, profile.invoice_prefix), ('Kukulaja Hair Studio', 'KHS'))

    def test_the_invoice_uses_the_salons_prefix(self):
        BusinessProfile.objects.create(tenant=self.tenant, business_name='Kukulaja', invoice_prefix='KHS')
        invoice = make_invoice(self.tenant)
        self.assertEqual(invoice.reference, 'KHS-0001')

    def test_the_invoice_defaults_to_inv_without_a_profile(self):
        invoice = make_invoice(self.tenant)
        self.assertEqual(invoice.reference, 'INV-0001')

    def test_printed_invoice_shows_the_salons_details_not_beauty_booked_up(self):
        BusinessProfile.objects.create(tenant=self.tenant, business_name='Kukulaja Hair Studio',
                                       address='12 High Street, Wigan', phone='01234 567890',
                                       email='hello@kukulaja.example', invoice_prefix='KHS',
                                       bank_details='Sort 12-34-56')
        invoice = make_invoice(self.tenant)
        response = self.client.get(reverse('frontend:invoice_print', args=[invoice.pk]))
        self.assertContains(response, 'Kukulaja Hair Studio')
        self.assertContains(response, '12 High Street, Wigan')
        self.assertContains(response, 'Sort 12-34-56')
        self.assertContains(response, 'KHS-0001')
        self.assertNotContains(response, 'Beauty Booked Up')
        self.assertNotContains(response, 'beautybookedup')
        self.assertNotContains(response, 'Terms and Conditions')

    def test_printed_invoice_falls_back_to_the_salon_name_without_a_profile(self):
        invoice = make_invoice(self.tenant)
        response = self.client.get(reverse('frontend:invoice_print', args=[invoice.pk]))
        self.assertContains(response, 'Kukulaja Hair Studio')
        self.assertNotContains(response, 'Beauty Booked Up')

    def test_another_salons_profile_is_not_shown(self):
        other_tenant, _ = make_account()
        other_tenant.name = 'Other Salon'
        other_tenant.save()
        BusinessProfile.objects.create(tenant=other_tenant, business_name='Other Salon Ltd', invoice_prefix='OSL')
        invoice = make_invoice(self.tenant)
        response = self.client.get(reverse('frontend:invoice_print', args=[invoice.pk]))
        self.assertNotContains(response, 'Other Salon')

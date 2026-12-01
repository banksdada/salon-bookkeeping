from datetime import date
from decimal import Decimal
from urllib.parse import quote

from django.test import TestCase
from django.urls import reverse

from apps.payments.test_access import make_account
from apps.salon.models import ClientInvoice


def make_invoice(tenant, client_email='jane@example.com'):
    invoice = ClientInvoice.objects.create(tenant=tenant, number=ClientInvoice.next_number(tenant),
                                           client_name='Jane Client', client_email=client_email,
                                           issue_date=date(2026, 12, 1), due_date=date(2026, 12, 5))
    invoice.lines.create(description='Colour', amount=Decimal('60.00'))
    return invoice


class InvoiceEmailLinkTests(TestCase):
    def setUp(self):
        self.tenant, self.user = make_account()
        self.tenant.name = 'Kukulaja Hair Studio'
        self.tenant.save()
        self.client.force_login(self.user)

    def test_print_page_has_an_email_link_to_the_client(self):
        invoice = make_invoice(self.tenant)
        response = self.client.get(reverse('frontend:invoice_print', args=[invoice.pk]))
        self.assertContains(response, 'href="mailto:jane@example.com?')

    def test_email_subject_names_the_invoice_and_salon(self):
        invoice = make_invoice(self.tenant)
        response = self.client.get(reverse('frontend:invoice_print', args=[invoice.pk]))
        self.assertContains(response, quote('Invoice INV-0001 from Kukulaja Hair Studio'))

    def test_email_body_has_the_total_and_a_link_to_the_invoice(self):
        invoice = make_invoice(self.tenant)
        response = self.client.get(reverse('frontend:invoice_print', args=[invoice.pk]))
        self.assertContains(response, quote('£60.00'))
        self.assertContains(response, quote(f'http://testserver/invoices/{invoice.pk}/'))

    def test_without_a_client_email_the_app_asks_for_one(self):
        invoice = make_invoice(self.tenant, client_email='')
        response = self.client.get(reverse('frontend:invoice_print', args=[invoice.pk]))
        self.assertNotContains(response, 'href="mailto:')
        self.assertContains(response, "Add the client's email to email this invoice.")

    def test_another_salons_invoice_email_is_not_shown(self):
        other_tenant, _ = make_account()
        invoice = make_invoice(other_tenant)
        response = self.client.get(reverse('frontend:invoice_print', args=[invoice.pk]))
        self.assertEqual(response.status_code, 404)

from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from apps.payments.models import PricingTier


class PricingTierAdminSaveTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser('boss', 'boss@example.com', 'pw-12345!')
        self.client.force_login(self.admin)
        self.tier = PricingTier.objects.create(name='Full Chair', price_per_month=Decimal('31.50'),
                                               stripe_product_id='prod_old', stripe_price_id='price_old')

    def test_admin_can_save_a_tier_with_no_usage_limits(self):
        url = reverse('admin:payments_pricingtier_change', args=[self.tier.pk])
        response = self.client.post(url, {
            'name': 'Full Chair', 'price_per_month': '31.50',
            'stripe_product_id': 'prod_new', 'stripe_price_id': 'price_new',
            'features': '', 'usage_limits': '{}',
        })
        self.assertEqual(response.status_code, 302)
        self.tier.refresh_from_db()
        self.assertEqual(self.tier.stripe_price_id, 'price_new')

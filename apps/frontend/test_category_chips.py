from datetime import date
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from apps.core.models import Profile
from apps.frontend.categories import popular_categories
from apps.payments.test_access import make_account
from apps.salon.models import Expense, Transaction
from apps.tenants.models import Tenant


def add_income(tenant, user, category):
    Transaction.objects.create(tenant=tenant, beautician=user, amount=Decimal('10'),
                               date=date(2026, 11, 1), category=category, transaction_type='income')


class PopularCategoriesTests(TestCase):
    def setUp(self):
        self.tenant, self.user = make_account()

    def test_most_used_categories_come_first_across_transactions_and_expenses(self):
        for _ in range(3):
            add_income(self.tenant, self.user, 'Treatments')
        add_income(self.tenant, self.user, 'Retail Stock')
        Expense.objects.create(tenant=self.tenant, amount=Decimal('5'),
                               date=date(2026, 11, 2), category='Retail Stock')
        Expense.objects.create(tenant=self.tenant, amount=Decimal('5'),
                               date=date(2026, 11, 2), category='Rent')
        self.assertEqual(popular_categories(self.tenant)[:2], ['Treatments', 'Retail Stock'])

    def test_other_salons_categories_are_not_shown(self):
        other = Tenant.objects.create(name='Other', slug='other')
        other_user = User.objects.create_user(username='o@example.com', password='x')
        Profile.objects.create(user=other_user, tenant=other)
        add_income(other, other_user, 'Secret Category')
        self.assertNotIn('Secret Category', popular_categories(self.tenant))

    def test_create_page_shows_quick_pick_buttons(self):
        add_income(self.tenant, self.user, 'Treatments')
        self.client.force_login(self.user)
        response = self.client.get(reverse('frontend:transaction_create'))
        self.assertContains(response, 'class="btn btn-outline-primary btn-sm me-1 mb-1 category-chip"')
        self.assertContains(response, 'data-category="Treatments"')

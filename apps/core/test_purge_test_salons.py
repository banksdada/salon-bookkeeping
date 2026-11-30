from io import StringIO

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase

from apps.core.models import Profile
from apps.tenants.models import Tenant


def make_salon(name, email, superuser=False):
    tenant = Tenant.objects.create(name=name, slug=name.lower().replace(' ', '-'))
    user = User.objects.create_user(username=email, email=email, password='x', is_superuser=superuser)
    Profile.objects.create(user=user, tenant=tenant)
    return tenant, user


class PurgeTestSalonsTests(TestCase):
    def setUp(self):
        self.owner_tenant, self.owner = make_salon('Owner Salon', 'owner@example.com', superuser=True)
        self.test_tenant, self.test_user = make_salon('Test Salon', 'test@example.com')

    def test_dry_run_removes_nothing(self):
        out = StringIO()
        call_command('purge_test_salons', stdout=out)
        self.assertIn('Dry run only', out.getvalue())
        self.assertTrue(Tenant.objects.filter(id=self.test_tenant.id).exists())
        self.assertTrue(User.objects.filter(id=self.test_user.id).exists())

    def test_confirm_removes_test_salon_and_keeps_superuser(self):
        call_command('purge_test_salons', '--confirm', stdout=StringIO())
        self.assertFalse(Tenant.objects.filter(id=self.test_tenant.id).exists())
        self.assertFalse(User.objects.filter(id=self.test_user.id).exists())
        self.assertTrue(Tenant.objects.filter(id=self.owner_tenant.id).exists())
        self.assertTrue(User.objects.filter(id=self.owner.id).exists())


class PurgeGuardTests(TestCase):
    def test_refuses_to_delete_when_no_superuser_exists(self):
        tenant, _ = make_salon('Only Salon', 'only@example.com')
        User.objects.filter(is_superuser=True).delete()
        out = StringIO()
        call_command('purge_test_salons', '--confirm', stdout=out)
        self.assertIn('No superuser account exists', out.getvalue())
        self.assertTrue(Tenant.objects.filter(id=tenant.id).exists())


class PurgeKeepTests(TestCase):
    def test_keep_email_protects_salon_and_user(self):
        tenant, user = make_salon('Sharon Salon', 'Sharon@example.com')
        make_salon('Owner Salon 2', 'owner2@example.com', superuser=True)
        call_command('purge_test_salons', '--confirm', '--keep', 'sharon@example.com', stdout=StringIO())
        self.assertTrue(Tenant.objects.filter(id=tenant.id).exists())
        self.assertTrue(User.objects.filter(id=user.id).exists())


class PurgeProtectedRecordsTests(TestCase):
    def test_removes_salon_with_transactions_without_protect_error(self):
        from datetime import date
        from decimal import Decimal
        from apps.salon.models import HMRCCategory, Transaction
        make_salon('Owner Two', 'owner2@example.com', superuser=True)
        tenant, user = make_salon('Busy Salon', 'busy@example.com')
        category = HMRCCategory.objects.create(tenant=tenant, name='Retail Stock')
        Transaction.objects.create(
            tenant=tenant, beautician=user, amount=Decimal('10.00'),
            date=date(2026, 11, 1), category=category,
        )
        call_command('purge_test_salons', '--confirm', stdout=StringIO())
        self.assertFalse(Tenant.objects.filter(id=tenant.id).exists())
        self.assertFalse(User.objects.filter(id=user.id).exists())

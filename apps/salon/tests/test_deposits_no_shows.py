import pytest
from decimal import Decimal
from django.utils import timezone
from apps.salon.models import Transaction
from apps.tenants.models import Tenant
from django.contrib.auth.models import User


@pytest.fixture
def tenant(db):
    return Tenant.objects.create(name="Test Tenant", slug="test-tenant")


@pytest.fixture
def user(db, tenant):
    return User.objects.create_user(username="testuser", email="test@example.com", password="testpass123")


@pytest.mark.django_db
def test_transaction_deposit(tenant, user):
    """Mark transaction as deposit"""
    txn = Transaction.objects.create(
        tenant=tenant, beautician=user, transaction_type='DEPOSIT',
        category='Deposits', amount=50.00, date=timezone.now().date(),
        is_deposit=True
    )
    assert txn.is_deposit is True
    assert txn.transaction_type == 'DEPOSIT'


@pytest.mark.django_db
def test_transaction_no_show(tenant, user):
    """Mark transaction as no-show"""
    txn = Transaction.objects.create(
        tenant=tenant, beautician=user, transaction_type='INCOME',
        category='Cancelled', amount=0.00, date=timezone.now().date(),
        is_no_show=True
    )
    assert txn.is_no_show is True
    assert txn.amount == Decimal('0.00')

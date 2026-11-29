import pytest
from django.utils import timezone
from apps.salon.models import Transaction
from apps.tenants.models import Tenant
from django.contrib.auth.models import User


@pytest.fixture
def tenant(db):
    """Create a test tenant."""
    return Tenant.objects.create(name="Test Tenant", slug="test-tenant")


@pytest.fixture
def user(db, tenant):
    """Create a test user."""
    user = User.objects.create_user(
        username="testuser",
        email="test@example.com",
        password="testpass123"
    )
    return user


@pytest.mark.django_db
def test_transaction_creation_income(tenant, user):
    """Create income transaction (appointment)"""
    transaction = Transaction.objects.create(
        tenant=tenant,
        beautician=user,
        transaction_type='INCOME',
        category='Appointment',
        amount=50.00,
        description='Haircut',
        date=timezone.now().date()
    )
    assert transaction.amount == 50.00
    assert transaction.transaction_type == 'INCOME'


@pytest.mark.django_db
def test_transaction_creation_expense(tenant, user):
    """Create expense transaction (product)"""
    transaction = Transaction.objects.create(
        tenant=tenant,
        beautician=user,
        transaction_type='EXPENSE',
        category='Materials',
        amount=12.50,
        description='Hair dye',
        date=timezone.now().date()
    )
    assert transaction.amount == 12.50
    assert transaction.transaction_type == 'EXPENSE'


@pytest.mark.django_db
def test_transaction_soft_delete(tenant, user):
    """Transactions are soft-deleted, not hard-deleted"""
    transaction = Transaction.objects.create(
        tenant=tenant,
        beautician=user,
        transaction_type='INCOME',
        category='Appointment',
        amount=50.00,
        date=timezone.now().date()
    )
    transaction.delete()
    assert Transaction.all_objects.filter(id=transaction.id).exists()
    assert not Transaction.objects.filter(id=transaction.id).exists()

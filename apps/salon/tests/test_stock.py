import pytest
from decimal import Decimal
from django.utils import timezone
from apps.salon.models import StockItem, Transaction
from apps.tenants.models import Tenant
from django.contrib.auth.models import User


@pytest.fixture
def tenant(db):
    """Create test tenant."""
    return Tenant.objects.create(name="Test Tenant", slug="test-tenant")


@pytest.fixture
def user(db, tenant):
    """Create test user."""
    user = User.objects.create_user(
        username="testuser",
        email="test@example.com",
        password="testpass123"
    )
    return user


@pytest.mark.django_db
def test_stock_item_creation(tenant):
    """Create stock item"""
    stock = StockItem.objects.create(
        tenant=tenant,
        name='Hair Dye',
        cost_per_unit=15.00,
        quantity_on_hand=10
    )
    assert stock.name == 'Hair Dye'
    assert stock.cost_per_unit == Decimal('15.00')
    assert stock.quantity_on_hand == Decimal('10')


@pytest.mark.django_db
def test_transaction_with_stock(tenant, user):
    """Transaction can track product usage"""
    stock = StockItem.objects.create(
        tenant=tenant,
        name='Hair Dye',
        cost_per_unit=15.00,
        quantity_on_hand=10
    )

    txn = Transaction.objects.create(
        tenant=tenant,
        beautician=user,
        transaction_type='EXPENSE',
        category='Materials',
        amount=7.50,
        date=timezone.now().date(),
        stock_item=stock,
        quantity_used=0.5
    )

    assert txn.stock_item == stock
    assert txn.quantity_used == Decimal('0.5')
    assert txn.amount == Decimal('7.50')  # 15 * 0.5

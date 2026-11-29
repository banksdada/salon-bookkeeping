import pytest
from decimal import Decimal
from django.utils import timezone
from apps.salon.models import Transaction
from apps.salon.services import calculate_totals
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
def test_calculate_weekly_totals(tenant, user):
    """Weekly totals group transactions by category"""
    week_start = timezone.now().date()
    Transaction.objects.create(
        tenant=tenant,
        beautician=user,
        transaction_type='INCOME',
        category='Appointment',
        amount=100.00,
        date=week_start
    )
    Transaction.objects.create(
        tenant=tenant,
        beautician=user,
        transaction_type='EXPENSE',
        category='Materials',
        amount=25.00,
        date=week_start
    )

    totals = calculate_totals(tenant, user, week_start, week_start)
    assert totals['total'] == Decimal('75.00')  # Income - Expense
    assert totals['by_category']['Appointment'] == Decimal('100.00')
    assert totals['by_category']['Materials'] == Decimal('-25.00')  # Expenses negative

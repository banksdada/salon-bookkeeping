import pytest
from decimal import Decimal
from django.utils import timezone
from apps.salon.models import Transaction
from apps.salon.services import calculate_tax_setaside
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
def test_tax_setaside_calculation(tenant, user):
    """Calculate tax set-aside from income"""
    week_start = timezone.now().date()
    Transaction.objects.create(
        tenant=tenant,
        beautician=user,
        transaction_type='INCOME',
        category='Appointment',
        amount=1000.00,
        date=week_start
    )

    result = calculate_tax_setaside(tenant, user, str(week_start), str(week_start), tax_rate=0.20)
    assert result['gross_income'] == Decimal('1000.00')
    assert result['recommended_setaside'] == Decimal('200.00')
    assert result['tax_rate'] == 0.20

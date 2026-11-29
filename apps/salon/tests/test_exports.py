import pytest
from datetime import datetime
from decimal import Decimal
from django.utils import timezone
from apps.salon.models import Transaction
from apps.salon.exports import export_csv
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
def test_export_csv(tenant, user):
    """Export transactions as CSV"""
    week_start = timezone.now().date()
    Transaction.objects.create(
        tenant=tenant,
        beautician=user,
        transaction_type='INCOME',
        category='Appointment',
        amount=50.00,
        description='Haircut',
        date=week_start
    )

    csv_bytes = export_csv(tenant, user, str(week_start), str(week_start))
    csv_text = csv_bytes.decode('utf-8')
    assert 'Date,Category,Type,Description,Amount' in csv_text
    assert 'Appointment,INCOME,Haircut,50.00' in csv_text

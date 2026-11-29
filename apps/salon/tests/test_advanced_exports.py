import pytest
from decimal import Decimal
from django.utils import timezone
from apps.salon.models import Transaction
from apps.salon.exports import export_pdf
from apps.tenants.models import Tenant
from django.contrib.auth.models import User


@pytest.fixture
def tenant(db):
    return Tenant.objects.create(name="Test Tenant", slug="test-tenant")


@pytest.fixture
def user(db, tenant):
    return User.objects.create_user(username="testuser", email="test@example.com", password="testpass123")


@pytest.mark.django_db
def test_export_pdf(tenant, user):
    """Export transactions to PDF"""
    week_start = timezone.now().date()
    Transaction.objects.create(
        tenant=tenant, beautician=user, transaction_type='INCOME', category='Appointment',
        amount=100.00, date=week_start
    )

    pdf_bytes = export_pdf(tenant, user, str(week_start), str(week_start))
    assert isinstance(pdf_bytes, bytes)
    assert len(pdf_bytes) > 0
    # PDF files start with %PDF
    assert pdf_bytes.startswith(b'%PDF') or b'PDF' in pdf_bytes[:100]

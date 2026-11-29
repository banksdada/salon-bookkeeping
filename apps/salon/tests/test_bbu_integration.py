import pytest
from apps.salon.integrations import sync_appointments_from_bbu
from apps.tenants.models import Tenant


@pytest.fixture
def tenant(db):
    """Create test tenant."""
    return Tenant.objects.create(name="Test Tenant", slug="test-tenant")


@pytest.mark.django_db
def test_bbu_sync_no_api_key(tenant):
    """BBU sync skipped when no API key"""
    result = sync_appointments_from_bbu(tenant)
    assert result['status'] == 'skipped'
    assert 'No BBU API key' in result['reason']


@pytest.mark.django_db
def test_bbu_sync_with_api_key(tenant):
    """BBU sync returns success even without actual appointments"""
    tenant.metadata = {'bbu_api_key': 'test_key_12345'}
    tenant.save()

    result = sync_appointments_from_bbu(tenant)
    assert result['status'] == 'success'
    assert result['synced'] == 0  # Mock API has no appointments

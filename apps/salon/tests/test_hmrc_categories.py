import pytest
from apps.salon.models import HMRCCategory
from apps.salon.utils import create_default_hmrc_categories
from apps.tenants.models import Tenant


@pytest.fixture
def tenant(db):
    """Create test tenant."""
    return Tenant.objects.create(name="Test Tenant", slug="test-tenant")


@pytest.mark.django_db
def test_hmrc_category_creation(tenant):
    """Create HMRC category"""
    category = HMRCCategory.objects.create(
        tenant=tenant,
        name='Materials',
        description='Salon materials'
    )
    assert category.name == 'Materials'
    assert category.description == 'Salon materials'
    assert category.tenant == tenant


@pytest.mark.django_db
def test_hmrc_category_unique_per_tenant(tenant):
    """Test that category name is unique per tenant"""
    HMRCCategory.objects.create(
        tenant=tenant,
        name='Materials'
    )
    # Creating same name in same tenant should fail
    with pytest.raises(Exception):  # IntegrityError
        HMRCCategory.objects.create(
            tenant=tenant,
            name='Materials'
        )


@pytest.mark.django_db
def test_hmrc_category_defaults(db):
    """New tenants get the standard HMRC categories via the signup helper."""
    tenant = Tenant.objects.create(name="Test Tenant", slug="test-tenant")
    create_default_hmrc_categories(tenant)
    assert HMRCCategory.objects.filter(tenant=tenant).count() == 10
    expected_names = [
        'Materials', 'Travel', 'Training', 'Insurance', 'Equipment',
        'Phone & Internet', 'Utilities', 'Office Rent', 'Professional Fees', 'Other'
    ]
    for name in expected_names:
        assert HMRCCategory.objects.filter(tenant=tenant, name=name).exists()

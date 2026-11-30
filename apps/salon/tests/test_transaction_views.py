import pytest
from django.test import Client
from rest_framework.test import APIClient
from apps.core.models import Profile
from apps.salon.models import Transaction
from apps.tenants.models import Tenant
from django.contrib.auth.models import User


@pytest.fixture
def tenant1(db):
    """Create first test tenant."""
    return Tenant.objects.create(name="Tenant 1", slug="tenant-1")


@pytest.fixture
def tenant2(db):
    """Create second test tenant."""
    return Tenant.objects.create(name="Tenant 2", slug="tenant-2")


@pytest.fixture
def user1(db, tenant1):
    """Create user in tenant1 (linked to the salon through their profile)."""
    user = User.objects.create_user(
        username="user1",
        email="user1@example.com",
        password="testpass123"
    )
    Profile.objects.create(user=user, tenant=tenant1)
    return user


@pytest.fixture
def user2(db, tenant2):
    """Create user in tenant2 (linked to the salon through their profile)."""
    user = User.objects.create_user(
        username="user2",
        email="user2@example.com",
        password="testpass123"
    )
    Profile.objects.create(user=user, tenant=tenant2)
    return user


@pytest.fixture
def api_client():
    """Return API client."""
    return APIClient()


@pytest.mark.django_db
def test_create_transaction(api_client, tenant1, user1):
    """POST /api/transactions/ creates income transaction"""
    api_client.force_authenticate(user=user1)
    response = api_client.post('/api/transactions/', {
        'beautician': user1.id,
        'transaction_type': 'INCOME',
        'category': 'Appointment',
        'amount': '50.00',
        'description': 'Haircut',
        'date': '2026-11-29',
        'payment_method': 'Card'
    }, format='json')
    assert response.status_code == 201
    assert Transaction.objects.filter(id=response.data['id']).exists()


@pytest.mark.django_db
def test_list_transactions_filtered_by_tenant(api_client, tenant1, tenant2, user1, user2):
    """GET /api/transactions/ returns only tenant's transactions"""
    # Create transactions for two different tenants
    Transaction.objects.create(
        tenant=tenant1,
        beautician=user1,
        transaction_type='INCOME',
        category='Appointment',
        amount=50.00,
        date='2026-11-29'
    )
    Transaction.objects.create(
        tenant=tenant2,
        beautician=user2,
        transaction_type='EXPENSE',
        category='Materials',
        amount=12.50,
        date='2026-11-29'
    )

    api_client.force_authenticate(user=user1)
    response = api_client.get('/api/transactions/')
    assert response.status_code == 200
    assert len(response.data) == 1  # Only tenant1's transaction

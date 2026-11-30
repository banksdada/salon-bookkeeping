from datetime import date

import pytest
from django.contrib.auth.models import User
from rest_framework.test import APIClient

from apps.core.models import Profile
from apps.salon.models import Transaction
from apps.tenants.models import Tenant


def make_salon(name):
    tenant = Tenant.objects.create(name=name, slug=name.lower().replace(' ', '-'))
    user = User.objects.create_user(
        username=f'{name.lower().replace(" ", "")}@example.com',
        email=f'{name.lower().replace(" ", "")}@example.com',
        password='pw-12345!',
    )
    Profile.objects.create(user=user, tenant=tenant)
    return tenant, user


@pytest.fixture
def salons(db):
    a_tenant, a_user = make_salon('Salon A')
    b_tenant, b_user = make_salon('Salon B')
    Transaction.objects.create(
        tenant=b_tenant, beautician=b_user, amount=99,
        transaction_type='INCOME', category='Appointment',
        date=date.today(), description='B secret',
    )
    return a_tenant, a_user, b_tenant, b_user


def test_list_ignores_header_and_shows_only_own_salon(salons):
    a_tenant, a_user, b_tenant, _ = salons
    client = APIClient()
    client.force_authenticate(user=a_user)
    response = client.get('/api/transactions/', HTTP_X_TENANT_ID=str(b_tenant.id))
    assert response.status_code == 200
    assert 'B secret' not in response.content.decode()


def test_create_ignores_header_and_saves_to_own_salon(salons):
    a_tenant, a_user, b_tenant, _ = salons
    client = APIClient()
    client.force_authenticate(user=a_user)
    response = client.post('/api/transactions/', {
        'beautician': a_user.id,
        'transaction_type': 'INCOME',
        'category': 'Appointment',
        'amount': '50.00',
        'description': 'Mine',
        'date': '2026-11-29',
        'payment_method': 'Card',
    }, format='json', HTTP_X_TENANT_ID=str(b_tenant.id))
    assert response.status_code == 201
    saved = Transaction.objects.get(description='Mine')
    assert saved.tenant == a_tenant


def test_user_without_a_salon_cannot_write(salons):
    orphan = User.objects.create_user(username='orphan@example.com', password='pw-12345!')
    client = APIClient()
    client.force_authenticate(user=orphan)
    response = client.post('/api/transactions/', {
        'transaction_type': 'INCOME', 'category': 'Appointment', 'amount': '5.00',
        'description': 'Orphan', 'date': '2026-11-29', 'payment_method': 'Card',
    }, format='json')
    assert response.status_code == 403
    assert not Transaction.objects.filter(description='Orphan').exists()


def test_user_without_a_salon_sees_no_records(salons):
    orphan = User.objects.create_user(username='orphan2@example.com', password='pw-12345!')
    client = APIClient()
    client.force_authenticate(user=orphan)
    response = client.get('/api/transactions/')
    assert response.status_code == 200
    assert 'B secret' not in response.content.decode()


def test_export_refuses_team_member_from_another_salon(salons):
    a_tenant, a_user, _, b_user = salons
    client = APIClient()
    client.force_authenticate(user=a_user)
    response = client.get('/api/api/export/', {
        'beautician_id': b_user.id, 'start_date': '2026-01-01', 'end_date': '2026-12-31',
    }, HTTP_X_TENANT_ID=str(a_tenant.id))
    assert response.status_code == 404


def test_export_allows_own_team_member(salons):
    a_tenant, a_user, _, _ = salons
    client = APIClient()
    client.force_authenticate(user=a_user)
    response = client.get('/api/api/export/', {
        'beautician_id': a_user.id, 'start_date': '2026-01-01', 'end_date': '2026-12-31',
    }, HTTP_X_TENANT_ID=str(a_tenant.id))
    assert response.status_code == 200


def test_tax_setaside_refuses_team_member_from_another_salon(salons):
    a_tenant, a_user, _, b_user = salons
    client = APIClient()
    client.force_authenticate(user=a_user)
    response = client.get('/api/api/tax-setaside/', {
        'beautician_id': b_user.id, 'start_date': '2026-01-01', 'end_date': '2026-12-31',
    }, HTTP_X_TENANT_ID=str(a_tenant.id))
    assert response.status_code == 404


def test_totals_refuses_team_member_from_another_salon(salons):
    a_tenant, a_user, _, b_user = salons
    client = APIClient()
    client.force_authenticate(user=a_user)
    response = client.get('/api/api/totals/', {
        'beautician_id': b_user.id, 'start_date': '2026-01-01', 'end_date': '2026-12-31',
    }, HTTP_X_TENANT_ID=str(a_tenant.id))
    assert response.status_code == 404

import pytest
from django.contrib.auth.models import User
from rest_framework.test import APIClient
from apps.core.models import Profile
from apps.tenants.models import Tenant
from apps.salon.models import Appointment, Client, Service, AppointmentStatus


@pytest.mark.django_db
def test_list_appointments_filtered_by_tenant():
    """Appointments from other tenants must not appear."""
    tenant = Tenant.objects.create(name="Salon A", slug="salon-a")
    other_tenant = Tenant.objects.create(name="Salon B", slug="salon-b")

    beautician = User.objects.create_user(username="jane", password="pass")
    Profile.objects.create(user=beautician, tenant=tenant)
    client = Client.objects.create(tenant=tenant, name="Alice", phone="07700000000")
    service = Service.objects.create(tenant=tenant, name="Haircut", price=25.00)

    # Create appointment for Salon A
    Appointment.objects.create(
        tenant=tenant,
        client=client,
        service=service,
        beautician=beautician,
        start_time="2026-12-01 10:00:00",
        status=AppointmentStatus.SCHEDULED
    )

    # Create appointment for Salon B
    client_b = Client.objects.create(tenant=other_tenant, name="Bob", phone="07700000001")
    service_b = Service.objects.create(tenant=other_tenant, name="Color", price=50.00)
    Appointment.objects.create(
        tenant=other_tenant,
        client=client_b,
        service=service_b,
        beautician=beautician,
        start_time="2026-12-01 11:00:00",
        status=AppointmentStatus.SCHEDULED
    )

    api_client = APIClient()
    api_client.force_authenticate(user=beautician)
    response = api_client.get("/api/appointments/")

    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["client"]["name"] == "Alice"

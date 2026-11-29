import pytest
from django.contrib.auth.models import User
from apps.salon.models import Appointment, Client, Service, AppointmentStatus
from apps.tenants.models import Tenant


@pytest.mark.django_db
def test_appointment_model_creation():
    """Test creating an Appointment with all required fields."""
    tenant = Tenant.objects.create(name="Test Salon", slug="test-salon")
    client = Client.objects.create(
        tenant=tenant,
        name="Alice",
        phone="07700000000",
        email="alice@example.com"
    )
    service = Service.objects.create(
        tenant=tenant,
        name="Haircut",
        duration_minutes=30,
        price=25.00
    )
    beautician = User.objects.create_user(username="jane", password="pass")

    appt = Appointment.objects.create(
        tenant=tenant,
        client=client,
        service=service,
        beautician=beautician,
        start_time="2026-12-01 10:00:00",
        status=AppointmentStatus.SCHEDULED
    )

    assert appt.client.name == "Alice"
    assert appt.service.price == 25.00
    assert appt.beautician.username == "jane"
    assert appt.status == AppointmentStatus.SCHEDULED


@pytest.mark.django_db
def test_client_model_creation():
    """Test creating a Client with required fields."""
    tenant = Tenant.objects.create(name="Test Salon", slug="test-salon")
    client = Client.objects.create(
        tenant=tenant,
        name="Bob",
        phone="07700000001",
        email="bob@example.com",
        service_history="Haircut, Color"
    )
    assert client.tenant == tenant
    assert client.phone == "07700000001"


@pytest.mark.django_db
def test_service_model_creation():
    """Test creating a Service."""
    tenant = Tenant.objects.create(name="Test Salon", slug="test-salon")
    service = Service.objects.create(
        tenant=tenant,
        name="Haircut",
        duration_minutes=30,
        price=25.00
    )
    assert service.name == "Haircut"
    assert service.duration_minutes == 30

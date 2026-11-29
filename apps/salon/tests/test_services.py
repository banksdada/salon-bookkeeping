import pytest
from django.contrib.auth.models import User
from apps.tenants.models import Tenant
from apps.salon.models import Appointment, Client, Service, AppointmentStatus
from apps.salon.services import check_appointment_conflict, calculate_income


@pytest.mark.django_db
def test_appointment_conflict_detected():
    """Should detect overlapping appointments."""
    tenant = Tenant.objects.create(name="Salon", slug="salon")
    beautician = User.objects.create_user(username="jane", password="pass")
    client = Client.objects.create(tenant=tenant, name="Alice")
    service = Service.objects.create(tenant=tenant, name="Haircut", duration_minutes=30, price=25.00)

    # 10:00-10:30
    Appointment.objects.create(
        tenant=tenant, client=client, service=service, beautician=beautician,
        start_time="2026-12-01 10:00:00", status=AppointmentStatus.SCHEDULED
    )

    # Try 10:15-10:45 (overlaps)
    conflict = check_appointment_conflict(
        tenant=tenant, beautician=beautician,
        start_time="2026-12-01 10:15:00", duration_minutes=30
    )
    assert conflict is True


@pytest.mark.django_db
def test_no_conflict_different_times():
    """Should not detect conflict if times don't overlap."""
    tenant = Tenant.objects.create(name="Salon", slug="salon")
    beautician = User.objects.create_user(username="jane", password="pass")
    client = Client.objects.create(tenant=tenant, name="Alice")
    service = Service.objects.create(tenant=tenant, name="Haircut", duration_minutes=30, price=25.00)

    Appointment.objects.create(
        tenant=tenant, client=client, service=service, beautician=beautician,
        start_time="2026-12-01 10:00:00", status=AppointmentStatus.SCHEDULED
    )

    # Try 11:00-11:30 (no overlap)
    conflict = check_appointment_conflict(
        tenant=tenant, beautician=beautician,
        start_time="2026-12-01 11:00:00", duration_minutes=30
    )
    assert conflict is False


@pytest.mark.django_db
def test_income_calculation_basic():
    """Should sum completed appointments."""
    tenant = Tenant.objects.create(name="Salon", slug="salon")
    beautician_jane = User.objects.create_user(username="jane", password="pass")
    beautician_zoe = User.objects.create_user(username="zoe", password="pass")
    client = Client.objects.create(tenant=tenant, name="Alice")
    haircut = Service.objects.create(tenant=tenant, name="Haircut", price=25.00)
    color = Service.objects.create(tenant=tenant, name="Color", price=50.00)

    # Create completed appointments
    Appointment.objects.create(
        tenant=tenant, client=client, service=haircut, beautician=beautician_jane,
        start_time="2026-12-01 10:00:00", status=AppointmentStatus.COMPLETED
    )
    Appointment.objects.create(
        tenant=tenant, client=client, service=color, beautician=beautician_zoe,
        start_time="2026-12-01 11:00:00", status=AppointmentStatus.COMPLETED
    )
    # Cancelled should not count
    Appointment.objects.create(
        tenant=tenant, client=client, service=haircut, beautician=beautician_jane,
        start_time="2026-12-02 10:00:00", status=AppointmentStatus.CANCELLED
    )

    income = calculate_income(tenant=tenant, start_date="2026-12-01", end_date="2026-12-02")

    assert income["total"] == 75.00
    assert income["by_beautician"][beautician_jane.id] == 25.00
    assert income["by_beautician"][beautician_zoe.id] == 50.00

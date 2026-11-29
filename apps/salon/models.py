from django.db import models
from django.contrib.auth.models import User
from apps.core.models import TenantModel


class AppointmentStatus(models.TextChoices):
    SCHEDULED = "scheduled", "Scheduled"
    COMPLETED = "completed", "Completed"
    CANCELLED = "cancelled", "Cancelled"
    NO_SHOW = "no_show", "No Show"


class Client(TenantModel):
    """Client (customer) profile."""
    name = models.CharField(max_length=255)
    phone = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    service_history = models.TextField(blank=True, help_text="Notes on past services")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Service(TenantModel):
    """Service offered by the salon (e.g., Haircut, Color)."""
    name = models.CharField(max_length=255)
    duration_minutes = models.PositiveIntegerField(default=30)
    price = models.DecimalField(max_digits=8, decimal_places=2)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.duration_minutes}min)"


class Appointment(TenantModel):
    """Appointment: client + service + beautician + time slot."""
    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name="appointments")
    service = models.ForeignKey(Service, on_delete=models.SET_NULL, null=True, related_name="appointments")
    beautician = models.ForeignKey(User, on_delete=models.CASCADE, related_name="appointments")

    start_time = models.DateTimeField()
    status = models.CharField(max_length=20, choices=AppointmentStatus.choices, default=AppointmentStatus.SCHEDULED)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-start_time"]
        unique_together = [["tenant", "beautician", "start_time"]]

    def __str__(self):
        return f"{self.client.name} - {self.service.name} ({self.start_time})"

    @property
    def end_time(self):
        from datetime import timedelta
        if self.service:
            return self.start_time + timedelta(minutes=self.service.duration_minutes)
        return None

from django.conf import settings
from django.db import models


class AssistantEvent(models.Model):
    """Activity log for the assistant. Stores outcomes only, never the typed sentence or audio."""

    class Outcome(models.TextChoices):
        DRAFT = 'draft', 'Draft shown'
        QUESTION = 'question', 'Question asked'
        UNAVAILABLE = 'unavailable', 'Assistant unavailable'

    tenant = models.ForeignKey('tenants.Tenant', on_delete=models.CASCADE, related_name='assistant_events')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    outcome = models.CharField(max_length=20, choices=Outcome.choices)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

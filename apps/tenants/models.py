from django.db import models
from django.contrib.auth.models import User

class Tenant(models.Model):
    """
    Represents a salon or beauty business as a tenant.
    Multi-tenant isolation: all data belongs to exactly one tenant.
    """
    name = models.CharField(max_length=255)
    slug = models.SlugField(max_length=255, unique=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

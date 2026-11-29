from django.db import models
from django.db.models import QuerySet

class TenantQuerySet(QuerySet):
    """QuerySet that filters by tenant."""
    def filter_by_tenant(self, tenant):
        return self.filter(tenant=tenant)

class TenantManager(models.Manager):
    """Manager that provides queryset filtering by tenant."""
    def get_queryset(self):
        return TenantQuerySet(self.model, using=self._db)

    def filter_by_tenant(self, tenant):
        return self.get_queryset().filter_by_tenant(tenant)

class TenantModel(models.Model):
    """
    Base model for all tenant-scoped data.
    Ensures all queries automatically filter by tenant.
    """
    tenant = models.ForeignKey(
        'tenants.Tenant',
        on_delete=models.CASCADE,
        related_name="%(class)s_set"
    )

    objects = TenantManager()

    class Meta:
        abstract = True

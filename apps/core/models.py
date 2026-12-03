from django.db import models
from django.db.models import QuerySet
from django.contrib.auth.models import User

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


class Profile(models.Model):
    """
    User profile linking a Django User to a Tenant.
    Each user belongs to exactly one tenant.
    """
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    tenant = models.ForeignKey(
        'tenants.Tenant',
        on_delete=models.CASCADE,
        related_name='profiles'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    terms_version = models.CharField(max_length=40, blank=True, default='')
    terms_accepted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f"{self.user.username} - {self.tenant.name}"


class HelpSearchMiss(models.Model):
    """Words typed into the help guide search that matched nothing.

    Deliberately has no link to a user or salon: it is used only to find gaps in the guide.
    """
    query = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

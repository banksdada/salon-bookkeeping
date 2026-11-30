from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.frontend.retention import is_due, purge_tenant
from apps.tenants.models import Tenant


class Command(BaseCommand):
    help = ('Lists closed salons past their retention period. Deletes them only with --execute.')

    def add_arguments(self, parser):
        parser.add_argument('--execute', action='store_true', help='Actually delete the data.')

    def handle(self, *args, **options):
        today = timezone.now().date()
        due = [tenant for tenant in Tenant.objects.all() if is_due(tenant, today)]
        if not due:
            self.stdout.write('No closed salons are past their retention period.')
            return
        for tenant in due:
            if options['execute']:
                purge_tenant(tenant)
                self.stdout.write(f'Purged {tenant.name} (id {tenant.pk}).')
            else:
                self.stdout.write(f'Would purge {tenant.name} (id {tenant.pk}). Run with --execute to delete.')

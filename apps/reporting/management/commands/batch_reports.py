import os
from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError

from apps.reporting.tasks import BatchReportProcessor, process_all_tenants


class Command(BaseCommand):
    help = 'Rebuild report summaries once, or run the nightly 2 AM UTC scheduler.'

    def add_arguments(self, parser):
        parser.add_argument('--tenant-id', type=int, help='Only rebuild this tenant')
        parser.add_argument('--tax-rate', type=Decimal, help='Tax rate, e.g. 0.20')
        parser.add_argument('--schedule', action='store_true', help='Run as a nightly scheduler')

    def handle(self, *args, **options):
        tax_rate = options['tax_rate'] or Decimal(os.getenv('TAX_SET_ASIDE_RATE', '0.20'))

        if options['schedule']:
            self.run_scheduler(tax_rate)
            return

        if options['tenant_id']:
            from apps.tenants.models import Tenant

            try:
                tenant = Tenant.objects.get(pk=options['tenant_id'])
            except Tenant.DoesNotExist as exc:
                raise CommandError(f"No tenant with id {options['tenant_id']}") from exc
            BatchReportProcessor(tenant, tax_rate=tax_rate).run()
            self.stdout.write(self.style.SUCCESS(f'Rebuilt reports for tenant {tenant.pk}.'))
            return

        count = process_all_tenants(tax_rate=tax_rate)
        self.stdout.write(self.style.SUCCESS(f'Rebuilt reports for {count} tenants.'))

    def run_scheduler(self, tax_rate):
        try:
            from apscheduler.schedulers.blocking import BlockingScheduler
        except ImportError as exc:
            raise CommandError(
                'APScheduler is required for --schedule. Install requirements.txt.'
            ) from exc

        def nightly():
            count = process_all_tenants(tax_rate=tax_rate)
            self.stdout.write(f'Nightly report batch rebuilt {count} tenants.')

        scheduler = BlockingScheduler(timezone='UTC')
        scheduler.add_job(nightly, 'cron', hour=2, minute=0)
        self.stdout.write('Report scheduler started; nightly run at 02:00 UTC.')
        try:
            scheduler.start()
        except KeyboardInterrupt:
            self.stdout.write('Report scheduler stopped.')

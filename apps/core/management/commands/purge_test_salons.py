from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Q
from django.core.management.base import BaseCommand

from apps.core.models import Profile
from apps.tenants.models import Tenant


class Command(BaseCommand):
    """
    Remove salons (tenants) and their users, keeping superuser accounts.

    Dry run by default: prints what would be removed and changes nothing.
    Add --confirm to actually delete.
    """
    help = 'Preview or remove test salons. Superuser accounts and their salons are kept.'

    def add_arguments(self, parser):
        parser.add_argument('--confirm', action='store_true',
                            help='Actually delete. Without this flag nothing is removed.')
        parser.add_argument('--keep', action='append', default=[], metavar='EMAIL',
                            help='Also keep the salon and user with this email. Repeat for more.')

    def handle(self, *args, **options):
        keep_emails = [e.strip().lower() for e in options['keep']]
        keep_q = Q(user__is_superuser=True)
        for email in keep_emails:
            keep_q |= Q(user__email__iexact=email)
        keep_profiles = Profile.objects.filter(keep_q)
        keep_tenant_ids = set(keep_profiles.values_list('tenant_id', flat=True))
        tenants = Tenant.objects.exclude(id__in=keep_tenant_ids)
        users = User.objects.exclude(is_superuser=True).exclude(profile__tenant_id__in=keep_tenant_ids)

        self.stdout.write(f'Salons to remove: {tenants.count()}')
        for name in tenants.values_list('name', flat=True):
            self.stdout.write(f'  - {name}')
        self.stdout.write(f'Users to remove: {users.count()}')
        for email in users.values_list('email', flat=True):
            self.stdout.write(f'  - {email or "(no email)"}')
        self.stdout.write(f'Kept (superusers): {User.objects.filter(is_superuser=True).count()} account(s)')

        if not User.objects.filter(is_superuser=True).exists():
            self.stdout.write(self.style.ERROR(
                'No superuser account exists, so nothing will be removed. '
                'Create your owner account first (createsuperuser).'))
            return

        if not options['confirm']:
            self.stdout.write(self.style.WARNING('Dry run only. Re-run with --confirm to delete.'))
            return

        user_ids = list(users.values_list('pk', flat=True))
        tenant_count = tenants.count()
        # Salons first: their transactions and expenses cascade away, which
        # frees the protected links to the users. All or nothing.
        with transaction.atomic():
            tenants.delete()
            User.objects.filter(pk__in=user_ids).delete()
        user_count = len(user_ids)
        self.stdout.write(self.style.SUCCESS(f'Removed {tenant_count} salon(s) and {user_count} user(s).'))

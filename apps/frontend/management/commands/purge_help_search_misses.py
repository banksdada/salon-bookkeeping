from django.core.management.base import BaseCommand

from apps.frontend.help_search_log import purge_old_misses


class Command(BaseCommand):
    help = 'Deletes help guide search misses older than 30 days.'

    def handle(self, *args, **options):
        purge_old_misses()
        self.stdout.write('Old help search misses deleted.')

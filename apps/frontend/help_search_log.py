from datetime import timedelta

from django.utils import timezone

from apps.core.models import HelpSearchMiss

RETENTION = timedelta(days=30)
MAX_LENGTH = 100


def purge_old_misses(now=None):
    now = now or timezone.now()
    HelpSearchMiss.objects.filter(created_at__lt=now - RETENTION).delete()


def record_miss(text):
    query = (text or '').strip()[:MAX_LENGTH]
    if not query:
        return
    purge_old_misses()
    HelpSearchMiss.objects.create(query=query)

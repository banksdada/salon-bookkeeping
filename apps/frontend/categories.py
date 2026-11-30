"""Categories this salon has used most, for quick-pick buttons."""
from django.db.models import Count

from apps.salon.models import Expense, Transaction


def popular_categories(tenant, limit=6):
    counts = {}
    for model in (Transaction, Expense):
        rows = model.objects.filter(tenant=tenant).values('category').annotate(n=Count('id'))
        for row in rows:
            name = row['category']
            if name:
                counts[name] = counts.get(name, 0) + row['n']
    ordered = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    return [name for name, _ in ordered[:limit]]

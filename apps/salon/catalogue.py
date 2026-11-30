"""Service groups, starter services and the rules for reading service lines from a booking form."""
from decimal import Decimal, InvalidOperation

from apps.salon.models import Service, ServiceGroup

DEFAULT_GROUPS = [
    'Lashes', 'Brows', 'Nails', 'Hair', 'Waxing', 'Facials & skin', 'Makeup', 'Massage', 'Tanning', 'Other',
]

STARTER_SERVICES = [
    ('Lash full set', 'Lashes'),
    ('Lash infill', 'Lashes'),
    ('Lash lift & tint', 'Lashes'),
    ('Brow lamination', 'Brows'),
    ('Gel manicure', 'Nails'),
    ('Acrylic full set', 'Nails'),
    ('Waxing', 'Waxing'),
    ('Facial', 'Facials & skin'),
]


def create_default_catalogue(tenant):
    """Give a new salon the default groups and starter services. Safe to run twice."""
    groups = {}
    for position, name in enumerate(DEFAULT_GROUPS):
        groups[name], _ = ServiceGroup.objects.get_or_create(
            tenant=tenant, name=name, defaults={'sort_order': position})
    for position, (name, group_name) in enumerate(STARTER_SERVICES):
        Service.objects.get_or_create(
            tenant=tenant, name=name,
            defaults={'group': groups[group_name], 'price': Decimal('0.00'),
                      'sort_order': position, 'duration_minutes': None})


def parse_service_lines(post, tenant):
    """Read service and price pairs from a booking. Returns (lines, error)."""
    lines = []
    for raw_id, raw_price in zip(post.getlist('service'), post.getlist('service_price')):
        if not raw_id:
            continue
        try:
            service = Service.objects.get(tenant=tenant, pk=int(raw_id), active=True)
        except (ValueError, Service.DoesNotExist):
            return [], 'One of the services is not available. Please pick it again.'
        try:
            price = Decimal(raw_price) if raw_price not in ('', None) else service.price
        except InvalidOperation:
            return [], 'Check the price for each service.'
        if price < 0:
            return [], 'Prices cannot be negative.'
        lines.append((service, price))
    return lines, ''


def service_option(service):
    """The fields the booking form needs for one service."""
    return {
        'id': service.pk,
        'name': service.name,
        'group': service.group.name if service.group else '',
        'price': f'{service.price:.2f}',
        'deposit': f'{service.deposit:.2f}' if service.deposit is not None else '',
        'sort_order': service.sort_order,
    }


def bookable_services(tenant):
    """Active services in visible groups, in the salon's own order."""
    services = Service.objects.filter(tenant=tenant, active=True).exclude(group__is_hidden=True)
    return [service_option(s) for s in services.select_related('group').order_by('sort_order', 'name')]

from apps.salon.models import HMRCCategory

DEFAULT_HMRC_CATEGORIES = [
    'Materials',
    'Travel',
    'Training',
    'Insurance',
    'Equipment',
    'Phone & Internet',
    'Utilities',
    'Office Rent',
    'Professional Fees',
    'Other',
]


def create_default_hmrc_categories(tenant):
    """Give a new tenant the standard set of HMRC expense categories."""
    created = []
    for name in DEFAULT_HMRC_CATEGORIES:
        category, was_created = HMRCCategory.objects.get_or_create(
            tenant=tenant,
            name=name,
            defaults={'description': f'HMRC category: {name}'},
        )
        if was_created:
            created.append(category)
    return created

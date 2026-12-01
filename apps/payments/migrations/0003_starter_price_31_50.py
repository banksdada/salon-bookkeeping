from decimal import Decimal

from django.db import migrations


def set_starter_price(apps, schema_editor):
    PricingTier = apps.get_model('payments', 'PricingTier')
    PricingTier.objects.filter(name='Starter').update(price_per_month=Decimal('31.50'))


class Migration(migrations.Migration):

    dependencies = [
        ('payments', '0002_webhookevent'),
    ]

    operations = [
        migrations.RunPython(set_starter_price, migrations.RunPython.noop),
    ]

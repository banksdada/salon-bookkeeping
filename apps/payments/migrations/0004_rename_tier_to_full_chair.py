from django.db import migrations


def rename_starter(apps, schema_editor):
    PricingTier = apps.get_model('payments', 'PricingTier')
    PricingTier.objects.filter(name='Starter').update(name='Full Chair')


class Migration(migrations.Migration):

    dependencies = [
        ('payments', '0003_starter_price_31_50'),
    ]

    operations = [
        migrations.RunPython(rename_starter, migrations.RunPython.noop),
    ]

from django.db import migrations


def create_default_offer(apps, schema_editor):
    PremiumOffer = apps.get_model("payments", "PremiumOffer")
    PremiumOffer.objects.get_or_create(
        slug="premium-30-jours",
        defaults={
            "name": "Premium 30 jours",
            "description": "Accès Premium aux exports PDF de vos CV et lettres.",
            "price": None,
            "currency": "CDF",
            "duration_days": 30,
            "is_active": True,
            "sort_order": 0,
        },
    )


class Migration(migrations.Migration):
    dependencies = [
        ("payments", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(
            create_default_offer,
            reverse_code=migrations.RunPython.noop,
        ),
    ]

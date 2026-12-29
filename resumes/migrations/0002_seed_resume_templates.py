from django.db import migrations


def create_default_templates(apps, schema_editor):
    ResumeTemplate = apps.get_model("resumes", "ResumeTemplate")
    templates = (
        (
            "Classic",
            "classic",
            "professional",
            "Un modèle sobre et intemporel.",
        ),
        (
            "Modern",
            "modern",
            "modern",
            "Un design contemporain et structuré.",
        ),
        (
            "Student",
            "student",
            "student",
            "Un modèle clair pour valoriser un parcours étudiant.",
        ),
        (
            "Professional",
            "professional",
            "professional",
            "Une présentation élégante pour les profils expérimentés.",
        ),
    )
    for name, slug, category, description in templates:
        ResumeTemplate.objects.get_or_create(
            slug=slug,
            defaults={
                "name": name,
                "category": category,
                "description": description,
                "is_active": True,
            },
        )


class Migration(migrations.Migration):
    dependencies = [
        ("resumes", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(
            create_default_templates,
            reverse_code=migrations.RunPython.noop,
        ),
    ]

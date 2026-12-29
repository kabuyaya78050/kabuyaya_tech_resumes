import django.db.models.deletion
from django.db import migrations, models


def create_default_templates(apps, schema_editor):
    CoverLetterTemplate = apps.get_model("cover_letters", "CoverLetterTemplate")
    templates = (
        (
            "Candidature classique",
            "classique",
            "classic",
            "Une lettre claire et professionnelle pour une candidature ciblée.",
            """Madame, Monsieur,

Je souhaite vous faire parvenir ma candidature pour le poste de [INTITULE DU POSTE] au sein de [NOM DE L'ENTREPRISE].

Fort(e) de [EXPERIENCE OU COMPETENCE PRINCIPALE], je suis convaincu(e) que mon profil correspond aux missions décrites. Au cours de [EXPERIENCE / FORMATION], j'ai notamment développé [REALISATION CONCRETE], ce qui m'a permis de [RESULTAT].

Je serais ravi(e) de mettre mes compétences au service de votre équipe et d'échanger avec vous lors d'un entretien.

Dans l'attente de votre retour, je vous prie d'agréer, Madame, Monsieur, mes salutations distinguées.""",
        ),
        (
            "Candidature spontanée",
            "candidature-spontanee",
            "spontaneous",
            "Une approche directe pour proposer vos compétences à une entreprise.",
            """Madame, Monsieur,

C'est avec grand intérêt que je vous adresse cette candidature spontanée pour rejoindre [NOM DE L'ENTREPRISE].

Votre activité dans le domaine de [DOMAINE] m'a particulièrement attiré(e). Mon expérience en [COMPETENCE] ainsi que ma capacité à [QUALITE] pourraient constituer un véritable apport à vos équipes.

Je reste disponible pour échanger sur les opportunités qui pourraient correspondre à mon profil.

Je vous remercie pour votre attention et vous prie d'agréer, Madame, Monsieur, mes salutations distinguées.""",
        ),
        (
            "Premier emploi ou stage",
            "premier-emploi-stage",
            "student",
            "Pour valoriser votre formation, vos stages et votre motivation.",
            """Madame, Monsieur,

Actuellement [FORMATION / STATUT], je souhaite rejoindre [NOM DE L'ENTREPRISE] pour le poste de [INTITULE DU POSTE].

Ma formation en [DOMAINE] m'a permis d'acquérir des connaissances solides en [COMPETENCES]. Lors de [PROJET OU STAGE], j'ai également pu développer [COMPETENCE] et obtenir [RESULTAT].

Motivé(e), sérieux(se) et désireux(se) d'apprendre, je suis convaincu(e) que cette opportunité me permettra de contribuer efficacement à vos projets tout en enrichissant mon expérience.

Je vous remercie pour votre attention et reste à votre disposition pour un entretien.""",
        ),
        (
            "Reconversion professionnelle",
            "reconversion-professionnelle",
            "career_change",
            "Pour expliquer votre changement de voie et mettre vos acquis en valeur.",
            """Madame, Monsieur,

Après [ANCIENNE ACTIVITE OU EXPERIENCE], je souhaite aujourd'hui me réorienter vers le domaine de [NOUVEAU DOMAINE] et postuler au poste de [INTITULE DU POSTE].

Cette évolution s'appuie sur [MOTIVATION] ainsi que sur [FORMATION OU COMPETENCE TRANSVERSALE]. Mes expériences précédentes m'ont appris à [QUALITE ACQUISE], une aptitude que je souhaite désormais mettre au service de [NOM DE L'ENTREPRISE].

Sensible à [VALEUR OU PROJET DE L'ENTREPRISE], je serais heureux(se) de vous présenter concrètement les compétences que je peux apporter.

Je vous remercie pour votre attention et vous prie d'agréer, Madame, Monsieur, mes salutations distinguées.""",
        ),
    )
    for name, slug, category, description, content in templates:
        CoverLetterTemplate.objects.get_or_create(
            slug=slug,
            defaults={
                "name": name,
                "category": category,
                "description": description,
                "content_template": content,
                "is_active": True,
            },
        )


class Migration(migrations.Migration):
    dependencies = [
        ("cover_letters", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="CoverLetterTemplate",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=100)),
                ("slug", models.SlugField(unique=True)),
                ("category", models.CharField(choices=[("classic", "Classique"), ("spontaneous", "Candidature spontanée"), ("student", "Étudiant"), ("career_change", "Reconversion")], max_length=30)),
                ("description", models.TextField(blank=True)),
                ("content_template", models.TextField()),
                ("preview_image", models.ImageField(blank=True, null=True, upload_to="letter_templates/")),
                ("is_active", models.BooleanField(default=True)),
            ],
        ),
        migrations.AddField(
            model_name="coverletter",
            name="template",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to="cover_letters.coverlettertemplate"),
        ),
        migrations.RunPython(
            create_default_templates,
            reverse_code=migrations.RunPython.noop,
        ),
    ]

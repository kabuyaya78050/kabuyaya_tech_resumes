
from django.db import models
from django.contrib.auth.models import User
from resumes.models import Resume


class CoverLetterTemplate(models.Model):
    class Category(models.TextChoices):
        CLASSIC = "classic", "Classique"
        SPONTANEOUS = "spontaneous", "Candidature spontanée"
        STUDENT = "student", "Étudiant"
        CAREER_CHANGE = "career_change", "Reconversion"

    name = models.CharField("Nom", max_length=100)
    slug = models.SlugField("Identifiant", unique=True)
    category = models.CharField(
        "Catégorie",
        max_length=30,
        choices=Category.choices,
    )
    description = models.TextField("Description", blank=True)
    content_template = models.TextField("Contenu du modèle")
    preview_image = models.ImageField(
        "Image d'aperçu",
        upload_to="letter_templates/",
        blank=True,
        null=True,
    )
    is_active = models.BooleanField("Actif", default=True)

    def __str__(self):
        return self.name


class CoverLetter(models.Model):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="cover_letters"
    )

    resume = models.ForeignKey(
        Resume,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="cover_letters"
    )

    title = models.CharField("Titre de la lettre", max_length=200)
    company_name = models.CharField("Nom de l'entreprise", max_length=200)
    company_address = models.CharField(
        "Adresse de l'entreprise",
        max_length=255,
        blank=True
    )

    position = models.CharField("Poste sollicité", max_length=150)
    recipient = models.CharField("Destinataire", max_length=150, blank=True)

    subject = models.CharField("Objet", max_length=200)
    content = models.TextField("Contenu de la lettre")
    template = models.ForeignKey(
        CoverLetterTemplate,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return self.title

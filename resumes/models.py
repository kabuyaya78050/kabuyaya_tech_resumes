
from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator, MaxValueValidator


class ResumeTemplate(models.Model):
    class Category(models.TextChoices):
        STUDENT = "student", "Étudiant"
        PROFESSIONAL = "professional", "Professionnel"
        CREATIVE = "creative", "Créatif"
        MODERN = "modern", "Moderne"

    name = models.CharField(max_length=100)
    slug = models.SlugField(unique=True)
    category = models.CharField(
        max_length=30,
        choices=Category.choices
    )
    description = models.TextField(blank=True)
    preview_image = models.ImageField(
        upload_to="templates/",
        blank=True,
        null=True
    )
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name


class Resume(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Brouillon"
        COMPLETED = "completed", "Terminé"

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="resumes"
    )

    template = models.ForeignKey(
        ResumeTemplate,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )

    title = models.CharField(max_length=150)
    full_name = models.CharField(max_length=150)
    post_name = models.CharField(max_length=150, blank=True)
    profession = models.CharField(max_length=150, blank=True)
    email = models.EmailField()
    phone = models.CharField(max_length=30)
    address = models.CharField(max_length=255, blank=True)
    city = models.CharField(max_length=100, blank=True)
    sex = models.CharField(max_length=30, blank=True)
    birth_date = models.DateField(null=True, blank=True)
    birth_place = models.CharField(max_length=150, blank=True)
    nationality = models.CharField(max_length=100, blank=True)
    marital_status = models.CharField(max_length=50, blank=True)

    photo = models.ImageField(
        upload_to="resumes/photos/",
        blank=True,
        null=True
    )

    profile = models.TextField(blank=True)
    personal_experience = models.TextField(blank=True)
    special_requirements = models.TextField(blank=True)
    declaration_enabled = models.BooleanField(default=False)
    declaration_text = models.TextField(
        blank=True,
        default=(
            "Je certifie sur l’honneur que les informations présentées dans "
            "ce CV sont exactes et reflètent fidèlement mon parcours, mes "
            "expériences et mes compétences."
        ),
    )
    declaration_city = models.CharField(max_length=100, blank=True)
    declaration_date = models.DateField(null=True, blank=True)
    website = models.URLField(blank=True)
    linkedin = models.URLField(blank=True)
    github = models.URLField(blank=True)

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return f"{self.full_name} - {self.title}"


class Education(models.Model):
    resume = models.ForeignKey(
        Resume,
        on_delete=models.CASCADE,
        related_name="educations"
    )

    institution = models.CharField(max_length=200)
    diploma = models.CharField(max_length=150)
    field = models.CharField(max_length=150, blank=True)
    location = models.CharField(max_length=150, blank=True)
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    is_current = models.BooleanField(default=False)
    description = models.TextField(blank=True)

    def __str__(self):
        return self.diploma


class Experience(models.Model):
    resume = models.ForeignKey(
        Resume,
        on_delete=models.CASCADE,
        related_name="experiences"
    )

    company = models.CharField(max_length=200)
    position = models.CharField(max_length=150)
    location = models.CharField(max_length=150, blank=True)
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    is_current = models.BooleanField(default=False)
    description = models.TextField()

    def __str__(self):
        return f"{self.position} - {self.company}"


class EntrepreneurialExperience(models.Model):
    resume = models.ForeignKey(
        Resume,
        on_delete=models.CASCADE,
        related_name="entrepreneurial_experiences",
    )
    description = models.TextField("Description libre", blank=True)

    def __str__(self):
        return self.description[:80]


class Skill(models.Model):
    class Level(models.TextChoices):
        BEGINNER = "beginner", "Débutant"
        INTERMEDIATE = "intermediate", "Intermédiaire"
        ADVANCED = "advanced", "Avancé"
        EXPERT = "expert", "Expert"

    resume = models.ForeignKey(
        Resume,
        on_delete=models.CASCADE,
        related_name="skills"
    )

    name = models.CharField(max_length=100)
    level = models.CharField(
        max_length=20,
        choices=Level.choices,
        default=Level.INTERMEDIATE
    )

    def __str__(self):
        return self.name


class Language(models.Model):
    class Level(models.TextChoices):
        BASIC = "basic", "Notions"
        INTERMEDIATE = "intermediate", "Intermédiaire"
        FLUENT = "fluent", "Courant"
        NATIVE = "native", "Langue maternelle"

    resume = models.ForeignKey(
        Resume,
        on_delete=models.CASCADE,
        related_name="languages"
    )

    name = models.CharField(max_length=100)
    level = models.CharField(
        max_length=20,
        choices=Level.choices
    )

    def __str__(self):
        return self.name


class Certification(models.Model):
    resume = models.ForeignKey(
        Resume,
        on_delete=models.CASCADE,
        related_name="certifications"
    )

    name = models.CharField(max_length=200)
    organization = models.CharField(max_length=200)
    date_obtained = models.DateField(null=True, blank=True)
    description = models.TextField(blank=True)

    def __str__(self):
        return self.name


class Interest(models.Model):
    resume = models.ForeignKey(
        Resume,
        on_delete=models.CASCADE,
        related_name="interests"
    )

    name = models.CharField(max_length=100)

    def __str__(self):
        return self.name


class Reference(models.Model):
    resume = models.ForeignKey(
        Resume,
        on_delete=models.CASCADE,
        related_name="references"
    )

    full_name = models.CharField(max_length=150)
    position = models.CharField(max_length=150)
    organization = models.CharField(max_length=150, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30, blank=True)

    def __str__(self):
        return self.full_name


from django import forms
from django.forms import inlineformset_factory

from .models import (
    Resume,
    Education,
    EntrepreneurialExperience,
    Experience,
    Skill,
    Language,
    Certification,
    Interest,
    Reference,
)


class StyledFormMixin:
    def apply_styles(self):
        for field in self.fields.values():
            field.widget.attrs.update({
                "class": "form-control",
                "placeholder": field.label,
            })


class ResumeForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Resume
        exclude = [
            "user",
            "created_at",
            "updated_at",
            "personal_experience",
        ]
        labels = {
            "template": "Modèle",
            "title": "Titre du CV",
            "full_name": "Nom complet (nom et prénom(s))",
            "post_name": "Postnom (facultatif)",
            "profession": "Profession",
            "email": "Adresse e-mail",
            "phone": "Téléphone",
            "address": "Adresse",
            "city": "Ville",
            "sex": "Sexe (facultatif)",
            "birth_date": "Date de naissance (facultatif)",
            "birth_place": "Lieu de naissance (facultatif)",
            "nationality": "Nationalité (facultatif)",
            "marital_status": "Situation familiale (facultatif)",
            "photo": "Photo de profil",
            "profile": "Profil professionnel",
            "personal_experience": "Expérience personnelle",
            "special_requirements": (
                "Exigences ou préoccupations particulières (facultatif)"
            ),
            "declaration_enabled": "Ajouter une déclaration sur l’honneur",
            "declaration_text": "Texte de la déclaration",
            "declaration_city": "Ville de signature (facultatif)",
            "declaration_date": "Date de signature (facultatif)",
            "website": "Site web",
            "linkedin": "Profil LinkedIn",
            "github": "Profil GitHub",
            "status": "État du CV",
        }
        widgets = {
            "birth_date": forms.DateInput(
                format="%Y-%m-%d",
                attrs={"type": "date"},
            ),
            "personal_experience": forms.Textarea(
                attrs={
                    "rows": 6,
                    "placeholder": "Décrivez votre expérience personnelle...",
                }
            ),
            "special_requirements": forms.Textarea(
                attrs={
                    "rows": 7,
                    "placeholder": (
                        "Décrivez le modèle de CV demandé, la structure à "
                        "respecter ou toute autre exigence particulière..."
                    ),
                }
            ),
            "declaration_text": forms.Textarea(
                attrs={"rows": 5},
            ),
            "declaration_date": forms.DateInput(
                format="%Y-%m-%d",
                attrs={"type": "date"},
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.apply_styles()
        self.fields["declaration_enabled"].widget.attrs["class"] = (
            "form-check-input"
        )

    def clean(self):
        cleaned_data = super().clean()
        if (
            cleaned_data.get("declaration_enabled")
            and not (cleaned_data.get("declaration_text") or "").strip()
        ):
            self.add_error(
                "declaration_text",
                "Saisissez le texte de la déclaration ou désactivez-la.",
            )
        return cleaned_data


class EducationForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Education
        exclude = ["resume"]
        labels = {
            "institution": "Établissement",
            "diploma": "Diplôme",
            "field": "Domaine d'études",
            "location": "Lieu",
            "start_date": "Date de début",
            "end_date": "Date de fin",
            "is_current": "Formation en cours",
            "description": "Description",
        }

        widgets = {
            "start_date": forms.DateInput(
                format="%Y-%m-%d",
                attrs={"type": "date"}
            ),
            "end_date": forms.DateInput(
                format="%Y-%m-%d",
                attrs={"type": "date"}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.apply_styles()


class ExperienceForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Experience
        exclude = ["resume"]
        labels = {
            "company": "Entreprise",
            "position": "Poste occupé",
            "location": "Lieu",
            "start_date": "Date de début",
            "end_date": "Date de fin",
            "is_current": "Poste actuel",
            "description": "Description",
        }

        widgets = {
            "start_date": forms.DateInput(
                format="%Y-%m-%d",
                attrs={"type": "date"}
            ),
            "end_date": forms.DateInput(
                format="%Y-%m-%d",
                attrs={"type": "date"}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.apply_styles()


class EntrepreneurialExperienceForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = EntrepreneurialExperience
        exclude = ["resume"]
        widgets = {
            "description": forms.Textarea(
                attrs={
                    "rows": 8,
                    "placeholder": (
                        "Décrivez votre parcours entrepreneurial, "
                        "votre entreprise ou vos initiatives personnelles..."
                    ),
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.apply_styles()


class SkillForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Skill
        exclude = ["resume"]
        labels = {
            "name": "Compétence",
            "level": "Niveau",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.apply_styles()


class LanguageForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Language
        exclude = ["resume"]
        labels = {
            "name": "Langue",
            "level": "Niveau",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.apply_styles()


class CertificationForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Certification
        exclude = ["resume"]
        labels = {
            "name": "Nom de la certification",
            "organization": "Organisme",
            "date_obtained": "Date d'obtention",
            "description": "Description",
        }

        widgets = {
            "date_obtained": forms.DateInput(
                format="%Y-%m-%d",
                attrs={"type": "date"}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.apply_styles()


class InterestForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Interest
        exclude = ["resume"]
        labels = {
            "name": "Centre d'intérêt",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.apply_styles()


class ReferenceForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Reference
        exclude = ["resume"]
        labels = {
            "full_name": "Nom complet",
            "position": "Fonction",
            "organization": "Organisation",
            "email": "Adresse e-mail",
            "phone": "Téléphone",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.apply_styles()


EducationFormSet = inlineformset_factory(
    Resume,
    Education,
    form=EducationForm,
    extra=1,
    can_delete=True,
    min_num=0,
    validate_min=False,
)

ExperienceFormSet = inlineformset_factory(
    Resume,
    Experience,
    form=ExperienceForm,
    extra=1,
    can_delete=True,
    min_num=0,
    validate_min=False,
)

EntrepreneurialExperienceFormSet = inlineformset_factory(
    Resume,
    EntrepreneurialExperience,
    form=EntrepreneurialExperienceForm,
    extra=1,
    can_delete=True,
    min_num=0,
    validate_min=False,
)

SkillFormSet = inlineformset_factory(
    Resume,
    Skill,
    form=SkillForm,
    extra=1,
    can_delete=True,
    min_num=0,
    validate_min=False,
)

LanguageFormSet = inlineformset_factory(
    Resume,
    Language,
    form=LanguageForm,
    extra=1,
    can_delete=True,
    min_num=0,
    validate_min=False,
)

CertificationFormSet = inlineformset_factory(
    Resume,
    Certification,
    form=CertificationForm,
    extra=1,
    can_delete=True,
    min_num=0,
    validate_min=False,
)

InterestFormSet = inlineformset_factory(
    Resume,
    Interest,
    form=InterestForm,
    extra=1,
    can_delete=True,
    min_num=0,
    validate_min=False,
)

ReferenceFormSet = inlineformset_factory(
    Resume,
    Reference,
    form=ReferenceForm,
    extra=1,
    can_delete=True,
    min_num=0,
    validate_min=False,
)

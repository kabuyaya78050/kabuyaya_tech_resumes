
from django import forms
from .models import CoverLetter


class CoverLetterForm(forms.ModelForm):

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["resume"].queryset = self.fields["resume"].queryset.filter(
            user=user
        )

    class Meta:
        model = CoverLetter

        exclude = ["user", "template", "created_at", "updated_at"]

        labels = {
            "resume": "CV associé",
            "title": "Titre de la lettre",
            "company_name": "Nom de l'entreprise",
            "company_address": "Adresse de l'entreprise",
            "position": "Poste sollicité",
            "recipient": "Destinataire",
            "subject": "Objet",
            "content": "Contenu de la lettre",
        }

        widgets = {
            "content": forms.Textarea(
                attrs={
                    "rows": 12,
                    "placeholder": "Rédigez votre lettre..."
                }
            )
        }

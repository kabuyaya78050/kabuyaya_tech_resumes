from datetime import timedelta

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from payments.models import PremiumOffer, Subscription
from resumes.models import Resume

from .forms import CoverLetterForm
from .models import CoverLetter, CoverLetterTemplate


class CoverLetterResumeOwnershipTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="letter-owner")
        self.other_user = User.objects.create_user(username="resume-owner")
        self.own_resume = Resume.objects.create(
            user=self.user,
            title="Mon CV",
            full_name="Camille Exemple",
            email="camille@example.com",
            phone="0123456789",
        )
        self.other_resume = Resume.objects.create(
            user=self.other_user,
            title="CV privé",
            full_name="Autre personne",
            email="autre@example.com",
            phone="0987654321",
        )
        self.offer = PremiumOffer.objects.create(
            name="Premium test",
            slug="premium-test",
            price="1000.00",
            duration_days=30,
        )

    def test_resume_choices_are_limited_to_current_user(self):
        form = CoverLetterForm(user=self.user)

        self.assertQuerySetEqual(
            form.fields["resume"].queryset,
            [self.own_resume],
        )

    def test_cannot_submit_another_users_resume(self):
        form = CoverLetterForm(
            data={
                "resume": self.other_resume.pk,
                "title": "Candidature",
                "company_name": "Entreprise",
                "company_address": "",
                "position": "Développeuse",
                "recipient": "",
                "subject": "Candidature",
                "content": "Bonjour, voici ma candidature.",
            },
            user=self.user,
        )

        self.assertFalse(form.is_valid())
        self.assertIn("resume", form.errors)

    def test_letter_pages_and_pdf_are_limited_to_owner(self):
        own_letter = CoverLetter.objects.create(
            user=self.user,
            resume=self.own_resume,
            title="Ma candidature",
            company_name="Entreprise",
            position="Développeuse",
            subject="Candidature",
            content="Bonjour.",
        )
        private_letter = CoverLetter.objects.create(
            user=self.other_user,
            resume=self.other_resume,
            title="Lettre privée",
            company_name="Autre entreprise",
            position="Ingénieur",
            subject="Candidature",
            content="Bonjour.",
        )

        self.client.force_login(self.user)
        now = timezone.now()
        Subscription.objects.create(
            user=self.user,
            offer=self.offer,
            status=Subscription.Status.ACTIVE,
            starts_at=now,
            ends_at=now + timedelta(days=30),
        )
        list_response = self.client.get(reverse("letter_list"))
        self.assertContains(list_response, own_letter.title)
        self.assertNotContains(list_response, private_letter.title)

        pdf_response = self.client.get(
            reverse("letter_download", args=[own_letter.pk])
        )
        self.assertEqual(pdf_response.status_code, 200)
        self.assertEqual(pdf_response["Content-Type"], "application/pdf")

        for route_name in ("letter_edit", "letter_delete", "letter_download"):
            response = self.client.get(
                reverse(route_name, args=[private_letter.pk])
            )
            self.assertEqual(response.status_code, 404)

    def test_letter_create_page_renders_for_authenticated_user(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("letter_create"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "cover_letters/form.html")

    @override_settings(MOBILE_MONEY_PAYMENTS_ENABLED=True)
    def test_letter_pdf_is_locked_without_active_subscription(self):
        letter = CoverLetter.objects.create(
            user=self.user,
            resume=self.own_resume,
            title="Ma candidature",
            company_name="Entreprise",
            position="Développeuse",
            subject="Candidature",
            content="Bonjour.",
        )
        self.client.force_login(self.user)

        list_response = self.client.get(reverse("letter_list"))
        self.assertContains(list_response, "Télécharger PDF")
        self.assertContains(
            list_response,
            reverse("letter_download", args=[letter.pk]),
        )
        self.assertNotContains(list_response, "Débloquer les PDF")

        response = self.client.get(
            reverse("letter_download", args=[letter.pk]),
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "payments/offers.html")
        self.assertContains(
            response,
            "Choisissez une offre pour télécharger votre lettre en PDF.",
        )

    def test_letter_pdf_download_works_when_payments_are_suspended(self):
        letter = CoverLetter.objects.create(
            user=self.user,
            resume=self.own_resume,
            title="Ma candidature",
            company_name="Entreprise",
            position="Développeuse",
            subject="Candidature",
            content="Bonjour.",
        )
        self.client.force_login(self.user)

        response = self.client.get(
            reverse("letter_download", args=[letter.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertTrue(response.content.startswith(b"%PDF"))

    def test_letter_template_gallery_and_create_prefill(self):
        template = CoverLetterTemplate.objects.create(
            name="Candidature test",
            slug="candidature-test",
            category="classic",
            description="Modèle de test.",
            content_template="Bonjour Madame, Monsieur.",
            is_active=True,
        )
        self.client.force_login(self.user)

        gallery_response = self.client.get(
            reverse("letter_template_gallery")
        )
        self.assertEqual(gallery_response.status_code, 200)
        self.assertContains(gallery_response, template.name)
        self.assertContains(
            gallery_response,
            "/static/images/letter-previews/classique.png",
        )

        use_response = self.client.post(
            reverse("letter_template_use", args=[template.slug])
        )
        self.assertEqual(use_response.status_code, 302)

        create_response = self.client.get(
            reverse("letter_create"),
            {"template": template.slug},
        )
        self.assertEqual(create_response.status_code, 200)
        self.assertContains(create_response, "Bonjour Madame, Monsieur.")

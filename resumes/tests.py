from datetime import date, timedelta

from django.contrib.auth.models import User
from django.conf import settings
from django.template.loader import render_to_string
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from weasyprint import HTML

from payments.models import PremiumOffer, Subscription
from .forms import ResumeForm
from .models import (
    Certification,
    Education,
    EntrepreneurialExperience,
    Experience,
    Interest,
    Language,
    Reference,
    Resume,
    ResumeTemplate,
    Skill,
)


class ResumeWorkflowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="cv-owner",
            password="test-password",
        )
        self.other_user = User.objects.create_user(
            username="other-owner",
            password="test-password",
        )
        self.template, _ = ResumeTemplate.objects.get_or_create(
            slug="classic",
            defaults={
                "name": "Classic",
                "category": ResumeTemplate.Category.PROFESSIONAL,
            },
        )
        self.resume = Resume.objects.create(
            user=self.user,
            template=self.template,
            title="Mon CV",
            full_name="Camille Exemple",
            email="camille@example.com",
            phone="0123456789",
        )

    def test_editor_loads_dynamic_form_script(self):
        self.client.force_login(self.user)

        response = self.client.get(
            reverse("resume_edit", args=[self.resume.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "js/resume-editor.js")

    def test_create_page_shows_full_french_resume_form_and_saves_related_data(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("resume_create"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Informations personnelles")
        self.assertNotContains(response, "Expérience personnelle")
        self.assertContains(response, "Nom complet")
        self.assertContains(response, "Formation")
        self.assertContains(response, "Expérience professionnelle")
        self.assertContains(response, "Une préoccupation particulière ?")
        self.assertContains(response, 'name="special_requirements"')
        self.assertContains(
            response,
            "https://wa.me/243803088540?text=Bonjour%20K-Tech",
        )
        self.assertContains(response, "Créer mon CV")
        self.assertContains(response, 'name="skills-TOTAL_FORMS"')
        self.assertContains(response, 'class="resume-stepper"')
        self.assertContains(response, 'data-resume-step="1"')
        self.assertContains(response, 'data-resume-step="4"')
        section_labels = [
            label for _, label, _ in response.context["formsets"]
        ]
        self.assertLess(
            section_labels.index("Compétences"),
            section_labels.index("Formation"),
        )

        form_data = {
            "title": "Mon nouveau CV",
            "full_name": "Camille Exemple",
            "profession": "Développeuse",
            "special_requirements": (
                "La société demande un CV sur deux pages avec une rubrique "
                "« Réalisations » avant les expériences."
            ),
            "email": "camille@example.com",
            "phone": "0123456789",
            "status": Resume.Status.DRAFT,
        }
        for formset_name in (
            "educations",
            "experiences",
            "skills",
            "languages",
            "certifications",
            "interests",
            "references",
        ):
            form_data[f"{formset_name}-TOTAL_FORMS"] = "1"
            form_data[f"{formset_name}-INITIAL_FORMS"] = "0"
            form_data[f"{formset_name}-MIN_NUM_FORMS"] = "0"
            form_data[f"{formset_name}-MAX_NUM_FORMS"] = "1000"
        form_data.update({
            "skills-0-name": "Python",
            "skills-0-level": Skill.Level.ADVANCED,
        })

        response = self.client.post(
            reverse("resume_create"),
            form_data,
            follow=True,
        )

        resume = Resume.objects.get(title="Mon nouveau CV")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.request["PATH_INFO"],
            reverse("resume_edit", args=[resume.pk]),
        )
        self.assertContains(response, "Modifier mon CV")
        self.assertContains(response, "Camille Exemple")
        self.assertContains(response, "Python")
        self.assertEqual(resume.skills.get().name, "Python")
        self.assertEqual(resume.personal_experience, "")
        self.assertEqual(
            resume.special_requirements,
            (
                "La société demande un CV sur deux pages avec une rubrique "
                "« Réalisations » avant les expériences."
            ),
        )

    def test_create_saves_multiple_entrepreneurial_experiences_from_free_text(self):
        self.client.force_login(self.user)

        form_data = {
            "title": "CV entrepreneurial",
            "full_name": "Camille Exemple",
            "profession": "Entrepreneuse",
            "email": "camille@example.com",
            "phone": "0123456789",
            "status": Resume.Status.DRAFT,
            "entrepreneurial_experiences-TOTAL_FORMS": "2",
            "entrepreneurial_experiences-INITIAL_FORMS": "0",
            "entrepreneurial_experiences-MIN_NUM_FORMS": "0",
            "entrepreneurial_experiences-MAX_NUM_FORMS": "1000",
            "entrepreneurial_experiences-0-description": (
                "J'ai lancé une boutique locale et géré son activité."
            ),
            "entrepreneurial_experiences-1-description": (
                "J'ai organisé une initiative de mentorat pour les jeunes."
            ),
        }

        response = self.client.post(
            reverse("resume_create"),
            form_data,
            follow=True,
        )

        resume = Resume.objects.get(title="CV entrepreneurial")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            list(
                resume.entrepreneurial_experiences.order_by("pk")
                .values_list("description", flat=True)
            ),
            [
                "J'ai lancé une boutique locale et géré son activité.",
                "J'ai organisé une initiative de mentorat pour les jeunes.",
            ],
        )
        self.assertContains(
            response,
            "Expériences entrepreneuriales et initiatives personnelles",
        )

    def test_optional_identity_and_custom_declaration_are_saved_and_rendered(self):
        default_html = render_to_string(
            "resumes/pdf/classic.html",
            {"resume": self.resume},
        )
        self.assertNotIn("Déclaration sur l’honneur", default_html)
        invalid_declaration_form = ResumeForm(
            data={
                "title": self.resume.title,
                "full_name": self.resume.full_name,
                "email": self.resume.email,
                "phone": self.resume.phone,
                "declaration_enabled": "on",
                "declaration_text": "",
            },
            instance=self.resume,
        )
        self.assertFalse(invalid_declaration_form.is_valid())
        self.assertIn(
            "declaration_text",
            invalid_declaration_form.errors,
        )
        self.client.force_login(self.user)

        response = self.client.post(
            reverse("resume_edit", args=[self.resume.pk]),
            {
                "template": str(self.template.pk),
                "title": self.resume.title,
                "full_name": self.resume.full_name,
                "post_name": "Mwamba",
                "profession": "Entrepreneuse",
                "email": self.resume.email,
                "phone": self.resume.phone,
                "address": self.resume.address,
                "city": "Goma",
                "sex": "Femme",
                "birth_date": "1995-04-12",
                "birth_place": "Bukavu",
                "nationality": "Congolaise",
                "marital_status": "Célibataire",
                "profile": self.resume.profile,
                "personal_experience": self.resume.personal_experience,
                "declaration_enabled": "on",
                "declaration_text": (
                    "Je certifie que les informations de mon CV sont exactes."
                ),
                "declaration_city": "Goma",
                "declaration_date": "2026-12-28",
                "website": self.resume.website,
                "linkedin": self.resume.linkedin,
                "github": self.resume.github,
                "status": self.resume.status,
            },
        )
        self.assertEqual(response.status_code, 302)
        self.resume.refresh_from_db()
        self.assertEqual(self.resume.post_name, "Mwamba")
        self.assertEqual(self.resume.birth_date, date(1995, 4, 12))
        self.assertTrue(self.resume.declaration_enabled)
        self.assertEqual(self.resume.declaration_city, "Goma")

        for slug in ("classic", "modern", "student", "professional"):
            html = render_to_string(
                f"resumes/pdf/{slug}.html",
                {"resume": self.resume},
            )
            self.assertIn("Mwamba", html)
            self.assertIn("12/04/1995", html)
            self.assertIn("Déclaration sur l’honneur", html)
            self.assertIn(
                "Je certifie que les informations de mon CV sont exactes.",
                html,
            )
            self.assertIn("Fait à Goma, le 28/12/2026", html)
            document = HTML(
                string=html,
                base_url=settings.BASE_DIR.as_uri(),
            ).render()
            rendered_text = " ".join(
                box.text
                for page in document.pages
                for box in page._page_box.descendants()
                if hasattr(box, "text")
            )
            self.assertIn(
                "déclaration sur l’honneur",
                rendered_text.casefold(),
            )
            self.assertIn("Signature", rendered_text)

    def test_create_saves_personal_information_when_optional_sections_are_empty(self):
        self.client.force_login(self.user)

        form_data = {
            "title": "CV sans expériences",
            "full_name": "Camille Exemple",
            "profession": "Développeuse web",
            "email": "camille@example.com",
            "phone": "0123456789",
            "address": "",
            "city": "",
            "profile": "",
            "website": "",
            "linkedin": "",
            "github": "",
            "status": Resume.Status.DRAFT,
        }
        for formset_name in (
            "educations",
            "experiences",
            "skills",
            "languages",
            "certifications",
            "interests",
            "references",
        ):
            form_data[f"{formset_name}-TOTAL_FORMS"] = "1"
            form_data[f"{formset_name}-INITIAL_FORMS"] = "0"
            form_data[f"{formset_name}-MIN_NUM_FORMS"] = "0"
            form_data[f"{formset_name}-MAX_NUM_FORMS"] = "1000"

        response = self.client.post(
            reverse("resume_create"),
            form_data,
            follow=True,
        )

        resume = Resume.objects.get(title="CV sans expériences")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.request["PATH_INFO"],
            reverse("resume_edit", args=[resume.pk]),
        )
        self.assertEqual(resume.profession, "Développeuse web")
        self.assertFalse(resume.experiences.exists())
        self.assertFalse(resume.educations.exists())
        self.assertFalse(resume.skills.exists())

    def test_create_deletes_marked_certification_without_cleaned_data_error(self):
        self.client.force_login(self.user)

        form_data = {
            "title": "CV avec certification supprimée",
            "full_name": "Camille Exemple",
            "profession": "Développeuse",
            "email": "camille@example.com",
            "phone": "0123456789",
            "status": Resume.Status.DRAFT,
        }
        for formset_name in (
            "educations",
            "experiences",
            "skills",
            "languages",
            "certifications",
            "interests",
            "references",
        ):
            form_data[f"{formset_name}-TOTAL_FORMS"] = "1"
            form_data[f"{formset_name}-INITIAL_FORMS"] = "0"
            form_data[f"{formset_name}-MIN_NUM_FORMS"] = "0"
            form_data[f"{formset_name}-MAX_NUM_FORMS"] = "1000"

        form_data.update({
            "certifications-0-name": "Certification temporaire",
            "certifications-0-organization": "",
            "certifications-0-DELETE": "on",
        })

        response = self.client.post(
            reverse("resume_create"),
            form_data,
            follow=True,
        )

        resume = Resume.objects.get(title="CV avec certification supprimée")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(resume.certifications.exists())

    def test_edit_deletes_marked_optional_element_without_required_field_errors(self):
        skill = Skill.objects.create(
            resume=self.resume,
            name="Compétence à supprimer",
            level=Skill.Level.INTERMEDIATE,
        )
        self.client.force_login(self.user)

        form_data = {
            "title": self.resume.title,
            "full_name": self.resume.full_name,
            "profession": self.resume.profession,
            "email": self.resume.email,
            "phone": self.resume.phone,
            "address": self.resume.address,
            "city": self.resume.city,
            "profile": self.resume.profile,
            "website": self.resume.website,
            "linkedin": self.resume.linkedin,
            "github": self.resume.github,
            "status": self.resume.status,
        }
        for formset_name in (
            "educations",
            "experiences",
            "skills",
            "languages",
            "certifications",
            "interests",
            "references",
        ):
            form_data[f"{formset_name}-TOTAL_FORMS"] = "1"
            form_data[f"{formset_name}-INITIAL_FORMS"] = "1" if formset_name == "skills" else "0"
            form_data[f"{formset_name}-MIN_NUM_FORMS"] = "0"
            form_data[f"{formset_name}-MAX_NUM_FORMS"] = "1000"

        form_data.update({
            "skills-0-id": str(skill.pk),
            "skills-0-name": skill.name,
            "skills-0-level": skill.level,
            "skills-0-DELETE": "on",
        })

        response = self.client.post(
            reverse("resume_edit", args=[self.resume.pk]),
            form_data,
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Skill.objects.filter(pk=skill.pk).exists())

    def test_edit_keeps_existing_education_experience_and_certification_dates(self):
        education = Education.objects.create(
            resume=self.resume,
            institution="Université Test",
            diploma="Licence",
            start_date=date(2020, 2, 3),
            end_date=date(2023, 6, 14),
        )
        experience = Experience.objects.create(
            resume=self.resume,
            company="Entreprise Test",
            position="Développeuse",
            start_date=date(2023, 7, 1),
            end_date=date(2025, 1, 31),
            description="Développement d'applications.",
        )
        certification = Certification.objects.create(
            resume=self.resume,
            name="Certification Django",
            organization="Organisme Test",
            date_obtained=date(2024, 10, 8),
        )
        self.client.force_login(self.user)

        edit_url = reverse("resume_edit", args=[self.resume.pk])
        page = self.client.get(edit_url)
        self.assertContains(
            page,
            'name="educations-0-start_date" value="2020-02-03"',
        )
        self.assertContains(
            page,
            'name="experiences-0-end_date" value="2025-01-31"',
        )
        self.assertContains(
            page,
            'name="certifications-0-date_obtained" value="2024-10-08"',
        )

        form_data = {
            "template": str(self.template.pk),
            "title": self.resume.title,
            "full_name": self.resume.full_name,
            "profession": "Développeuse senior",
            "email": self.resume.email,
            "phone": self.resume.phone,
            "address": self.resume.address,
            "city": self.resume.city,
            "profile": self.resume.profile,
            "personal_experience": self.resume.personal_experience,
            "website": self.resume.website,
            "linkedin": self.resume.linkedin,
            "github": self.resume.github,
            "status": self.resume.status,
        }
        object_data = {
            "educations": (
                education.pk,
                {
                    "institution": education.institution,
                    "diploma": education.diploma,
                    "start_date": "2020-02-03",
                    "end_date": "2023-06-14",
                },
            ),
            "experiences": (
                experience.pk,
                {
                    "company": experience.company,
                    "position": experience.position,
                    "start_date": "2023-07-01",
                    "end_date": "2025-01-31",
                    "description": experience.description,
                },
            ),
            "certifications": (
                certification.pk,
                {
                    "name": certification.name,
                    "organization": certification.organization,
                    "date_obtained": "2024-10-08",
                },
            ),
        }
        formset_names = (
            "educations",
            "experiences",
            "skills",
            "languages",
            "certifications",
            "interests",
            "references",
        )
        for formset_name in formset_names:
            initial_count = 1 if formset_name in object_data else 0
            form_data.update({
                f"{formset_name}-TOTAL_FORMS": str(initial_count + 1),
                f"{formset_name}-INITIAL_FORMS": str(initial_count),
                f"{formset_name}-MIN_NUM_FORMS": "0",
                f"{formset_name}-MAX_NUM_FORMS": "1000",
            })
            if formset_name in object_data:
                object_pk, fields = object_data[formset_name]
                form_data[f"{formset_name}-0-id"] = str(object_pk)
                form_data.update({
                    f"{formset_name}-0-{field_name}": value
                    for field_name, value in fields.items()
                })

        response = self.client.post(edit_url, form_data)
        self.assertEqual(response.status_code, 302)

        education.refresh_from_db()
        experience.refresh_from_db()
        certification.refresh_from_db()
        self.assertEqual(education.start_date, date(2020, 2, 3))
        self.assertEqual(education.end_date, date(2023, 6, 14))
        self.assertEqual(experience.start_date, date(2023, 7, 1))
        self.assertEqual(experience.end_date, date(2025, 1, 31))
        self.assertEqual(certification.date_obtained, date(2024, 10, 8))
        self.resume.refresh_from_db()
        self.assertEqual(self.resume.profession, "Développeuse senior")

    def test_resume_list_and_template_gallery_render(self):
        self.client.force_login(self.user)

        list_response = self.client.get(reverse("resume_list"))
        self.assertEqual(list_response.status_code, 200)
        self.assertContains(list_response, self.resume.title)
        self.assertContains(list_response, "Télécharger le PDF")
        self.assertContains(
            list_response,
            reverse("resume_download", args=[self.resume.pk]),
        )
        self.assertNotContains(list_response, "Débloquer les PDF")

        gallery_response = self.client.get(
            reverse("template_gallery", args=[self.resume.pk])
        )
        self.assertEqual(gallery_response.status_code, 200)
        self.assertContains(gallery_response, "Student")
        self.assertContains(
            gallery_response,
            "/static/images/resume-previews/modern.png",
        )

    def test_all_default_templates_preview_as_inline_pdfs_for_owner_only(self):
        self.client.force_login(self.user)
        offer = PremiumOffer.objects.create(
            name="Premium test",
            slug="premium-test",
            price="1000.00",
            duration_days=30,
        )
        now = timezone.now()
        Subscription.objects.create(
            user=self.user,
            offer=offer,
            status=Subscription.Status.ACTIVE,
            starts_at=now,
            ends_at=now + timedelta(days=30),
        )

        templates = ResumeTemplate.objects.filter(is_active=True).order_by("slug")
        self.assertSetEqual(
            set(templates.values_list("slug", flat=True)),
            {"classic", "modern", "student", "professional"},
        )
        for template in templates:
            self.resume.template = template
            self.resume.save(update_fields=["template", "updated_at"])
            response = self.client.get(
                reverse("resume_preview", args=[self.resume.pk])
            )
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response["Content-Type"], "application/pdf")
            self.assertTrue(
                response["Content-Disposition"].startswith("inline;")
            )
            self.assertTrue(response.content.startswith(b"%PDF"))

        self.client.force_login(self.other_user)
        response = self.client.get(
            reverse("resume_preview", args=[self.resume.pk])
        )
        self.assertEqual(response.status_code, 404)

    def test_pdf_templates_wrap_long_text_and_use_distinct_layouts(self):
        long_text = "x" * 300
        self.resume.profile = long_text
        self.resume.save(
            update_fields=["profile", "personal_experience", "updated_at"]
        )
        Skill.objects.create(
            resume=self.resume,
            name="Compétence de test",
            level=Skill.Level.ADVANCED,
        )
        Education.objects.create(
            resume=self.resume,
            institution="Établissement de test",
            diploma="Diplôme de test",
            start_date="2020-09-01",
        )

        layouts = {}
        for slug in ("classic", "modern", "professional", "student"):
            html = render_to_string(
                f"resumes/pdf/{slug}.html",
                {"resume": self.resume},
            )
            document = HTML(
                string=html,
                base_url=settings.BASE_DIR.as_uri(),
            ).render()
            page = document.pages[0]._page_box
            boxes = list(page.descendants())
            text_boxes = [
                box for box in boxes
                if hasattr(box, "text")
            ]
            self.assertGreaterEqual(
                sum(len(box.text) for box in text_boxes if "x" in box.text),
                len(long_text),
            )

            printable_right = page.width + page.margin_left
            overflowing_text = [
                (
                    box.position_x,
                    box.width,
                    box.text[:50],
                )
                for box in text_boxes
                if box.position_x + box.width > printable_right + 1
            ]
            self.assertFalse(
                overflowing_text,
                f"{slug} PDF content extends past the printable page width: "
                f"{overflowing_text}",
            )

            def has_class(box, class_name):
                element = getattr(box, "element", None)
                return (
                    element is not None
                    and class_name in element.get("class", "").split()
                )

            primary = next(box for box in boxes if has_class(box, "resume-primary"))
            sidebar = next(box for box in boxes if has_class(box, "resume-sidebar"))
            layouts[slug] = (primary.position_x, sidebar.position_x)
            section_positions = {
                class_name: next(
                    box.position_y
                    for box in boxes
                    if has_class(box, class_name)
                )
                for class_name in (
                    "profile-section",
                    "skills-section",
                    "education-section",
                )
            }
            self.assertLess(
                section_positions["profile-section"],
                section_positions["skills-section"],
            )
            self.assertLess(
                section_positions["skills-section"],
                section_positions["education-section"],
            )

        for slug in ("classic", "student"):
            self.assertAlmostEqual(*layouts[slug])
        for slug in ("modern", "professional"):
            self.assertGreater(layouts[slug][1], layouts[slug][0])

    def test_all_templates_render_optional_sections_and_profile_only(self):
        self.resume.profile = "Profil professionnel complet"
        self.resume.personal_experience = "Bénévolat et projets personnels."
        self.resume.save(
            update_fields=["profile", "personal_experience", "updated_at"]
        )
        Skill.objects.create(
            resume=self.resume,
            name="Python",
            level=Skill.Level.EXPERT,
        )
        Education.objects.create(
            resume=self.resume,
            institution="Université Test",
            diploma="Licence Informatique",
            start_date="2020-09-01",
            end_date="2023-06-30",
            is_current=False,
        )
        Experience.objects.create(
            resume=self.resume,
            company="Entreprise Test",
            position="Développeur",
            location="Kinshasa",
            start_date="2024-01-01",
            end_date="2024-12-31",
            is_current=False,
            description="Développement d'une application professionnelle.",
        )
        Language.objects.create(
            resume=self.resume,
            name="Français",
            level=Language.Level.NATIVE,
        )
        Certification.objects.create(
            resume=self.resume,
            name="Certification Django",
            organization="OpenClassrooms",
            date_obtained="2025-06-15",
        )
        Interest.objects.create(
            resume=self.resume,
            name="Programmation",
        )
        Reference.objects.create(
            resume=self.resume,
            full_name="Jean Exemple",
            position="Manager",
            organization="Entreprise Test",
            email="jean@example.com",
        )
        EntrepreneurialExperience.objects.create(
            resume=self.resume,
            description="J'ai lancé une boutique locale et développé son activité.",
        )
        EntrepreneurialExperience.objects.create(
            resume=self.resume,
            description="J'ai organisé un programme de mentorat indépendant.",
        )

        for slug in ("classic", "modern", "student", "professional"):
            html = render_to_string(
                f"resumes/pdf/{slug}.html",
                {"resume": self.resume},
            )
            self.assertIn("Profil professionnel complet", html)
            self.assertIn("Bénévolat et projets personnels.", html)
            self.assertIn("Expérience personnelle", html)
            self.assertIn("Développeur", html)
            self.assertIn("Français", html)
            self.assertIn("Certification Django", html)
            self.assertIn("Expériences entrepreneuriales", html)
            self.assertIn("boutique locale", html)
            self.assertIn("programme de mentorat", html)
            self.assertIn("01/09/2020", html)
            self.assertIn("30/06/2023", html)
            self.assertIn("01/01/2024", html)
            self.assertIn("31/12/2024", html)
            self.assertIn("15/06/2025", html)
            document = HTML(
                string=html,
                base_url=settings.BASE_DIR.as_uri(),
            ).render()
            rendered_text = " ".join(
                box.text
                for page in document.pages
                for box in page._page_box.descendants()
                if hasattr(box, "text")
            )
            self.assertIn("boutique locale", rendered_text)
            self.assertIn("programme de mentorat", rendered_text)
            self.assertGreater(len(document.pages), 0)
            self.assertTrue(
                any(
                    "Développeur" in (getattr(box, "text", "") or "")
                    for page in document.pages
                    for box in page._page_box.descendants()
                ),
                f"{slug} PDF does not render the experience section",
            )

        self.resume.profile = "Profil sans autres sections"
        self.resume.personal_experience = ""
        self.resume.save(update_fields=["profile", "updated_at"])
        for related_name in (
            "skills",
            "educations",
            "experiences",
            "entrepreneurial_experiences",
            "languages",
            "certifications",
            "interests",
            "references",
        ):
            getattr(self.resume, related_name).all().delete()

        for slug in ("classic", "modern", "student", "professional"):
            html = render_to_string(
                f"resumes/pdf/{slug}.html",
                {"resume": self.resume},
            )
            document = HTML(
                string=html,
                base_url=settings.BASE_DIR.as_uri(),
            ).render()
            self.assertGreater(len(document.pages), 0)
            self.assertIn("Profil sans autres sections", html)

    @override_settings(MOBILE_MONEY_PAYMENTS_ENABLED=True)
    def test_resume_pdf_access_requires_active_subscription(self):
        self.client.force_login(self.user)

        for route_name in ("resume_preview", "resume_download"):
            response = self.client.get(
                reverse(route_name, args=[self.resume.pk])
            )
            self.assertRedirects(response, reverse("payment_offers"))

    def test_resume_download_works_without_payment_when_payments_are_suspended(self):
        self.client.force_login(self.user)

        download_response = self.client.get(
            reverse("resume_download", args=[self.resume.pk])
        )
        preview_response = self.client.get(
            reverse("resume_preview", args=[self.resume.pk])
        )

        self.assertEqual(download_response.status_code, 200)
        self.assertEqual(download_response["Content-Type"], "application/pdf")
        self.assertTrue(download_response.content.startswith(b"%PDF"))
        self.assertRedirects(preview_response, reverse("payment_offers"))

    def test_duplicate_copies_related_skills(self):
        self.resume.personal_experience = "Bénévolat régulier."
        self.resume.special_requirements = (
            "CV spécifique demandé par l'entreprise."
        )
        self.resume.post_name = "Mwamba"
        self.resume.declaration_enabled = True
        self.resume.declaration_text = "Déclaration à conserver."
        self.resume.save(
            update_fields=[
                "personal_experience",
                "special_requirements",
                "post_name",
                "declaration_enabled",
                "declaration_text",
                "updated_at",
            ]
        )
        EntrepreneurialExperience.objects.create(
            resume=self.resume,
            description="Initiative entrepreneuriale à dupliquer.",
        )
        Skill.objects.create(
            resume=self.resume,
            name="Python",
            level=Skill.Level.ADVANCED,
        )
        self.client.force_login(self.user)

        response = self.client.post(
            reverse("resume_duplicate", args=[self.resume.pk])
        )

        self.assertEqual(response.status_code, 302)
        duplicate = Resume.objects.get(title="Mon CV (copie)")
        self.assertQuerySetEqual(
            duplicate.skills.values_list("name", flat=True),
            ["Python"],
        )
        self.assertEqual(
            duplicate.personal_experience,
            "Bénévolat régulier.",
        )
        self.assertEqual(
            duplicate.special_requirements,
            "CV spécifique demandé par l'entreprise.",
        )
        self.assertEqual(duplicate.post_name, "Mwamba")
        self.assertTrue(duplicate.declaration_enabled)
        self.assertEqual(
            duplicate.declaration_text,
            "Déclaration à conserver.",
        )
        self.assertEqual(
            duplicate.entrepreneurial_experiences.get().description,
            "Initiative entrepreneuriale à dupliquer.",
        )
        self.assertEqual(self.resume.skills.count(), 1)

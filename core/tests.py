from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from unittest.mock import patch


class PortalViewTests(TestCase):
    def test_one_time_admin_setup_requires_token_and_creates_superuser(self):
        with patch.dict("os.environ", {"ADMIN_SETUP_TOKEN": ""}):
            response = self.client.get(reverse("setup_admin"))
            self.assertEqual(response.status_code, 404)

    def test_admin_setup_locks_after_wrong_token_attempts(self):
        with patch.dict(
            "os.environ",
            {"ADMIN_SETUP_TOKEN": "x" * 32},
        ):
            url = reverse("setup_admin")
            for attempt in range(5):
                response = self.client.post(
                    url,
                    {
                        "setup_token": "bad-token",
                        "username": f"attempt-{attempt}",
                        "email": f"attempt-{attempt}@example.com",
                        "password": "MotDePasseWeb123!",
                        "password_confirm": "MotDePasseWeb123!",
                    },
                )
                self.assertEqual(response.status_code, 200)

            response = self.client.post(
                url,
                {
                    "setup_token": "bad-token",
                    "username": "locked-user",
                    "email": "locked@example.com",
                    "password": "MotDePasseWeb123!",
                    "password_confirm": "MotDePasseWeb123!",
                },
            )
            self.assertEqual(response.status_code, 429)

    def test_home_page_renders_for_anonymous_user(self):
        response = self.client.get(reverse("home"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "core/home.html")
        self.assertContains(response, "K-TECH CV BUILDER")
        self.assertContains(response, "Le CV résume votre parcours")
        self.assertContains(response, "La lettre explique pourquoi le poste")
        self.assertContains(response, "Discutons d’abord de votre CV")
        self.assertContains(
            response,
            "Les entreprises ont chacune leurs façons de faire le CV.",
        )
        self.assertContains(
            response,
            "https://wa.me/243803088540?text=Bonjour%20K-Tech%2C%20je%20souhaite%20discuter%20de%20mon%20CV.",
        )
        self.assertNotContains(response, "Créer mon compte")
        self.assertNotContains(response, "Prêt à valoriser votre parcours ?")
        self.assertNotContains(response, "Commencez à créer votre CV")
        self.assertNotContains(response, "Kabuyaya")

    def test_auth_pages_load_password_visibility_script(self):
        register_response = self.client.get(reverse("register"))
        login_response = self.client.get(reverse("login"))

        self.assertEqual(register_response.status_code, 200)
        self.assertEqual(login_response.status_code, 200)
        self.assertContains(register_response, 'type="password"')
        self.assertContains(login_response, 'type="password"')
        self.assertContains(register_response, "js/site-nav.")
        self.assertContains(login_response, "js/site-nav.")

    def test_dashboard_requires_login_and_renders_for_user(self):
        url = reverse("dashboard")
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response["Location"])

        user = User.objects.create_user(username="dashboard-user")
        self.client.force_login(user)
        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["resume_count"], 0)
        self.assertEqual(response.context["letter_count"], 0)

    def test_custom_admin_dashboard_requires_staff_and_renders(self):
        user = User.objects.create_user(
            username="regular-user",
            password="test-password",
        )
        self.client.force_login(user)
        response = self.client.get(reverse("admin_dashboard"))
        self.assertEqual(response.status_code, 302)

        staff = User.objects.create_user(
            username="staff-user",
            password="test-password",
            is_staff=True,
        )
        self.client.force_login(staff)
        response = self.client.get(reverse("admin_dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Tableau de bord K-Tech")
        self.assertContains(response, "Derniers utilisateurs")
        self.assertContains(response, "Ouvrir l’administration Django")

        management_response = self.client.get(reverse("admin_users"))
        self.assertEqual(management_response.status_code, 200)
        self.assertContains(management_response, "Utilisateurs")
        self.assertContains(
            management_response,
            reverse("admin:auth_user_changelist"),
        )

        for route_name in (
            "admin_resumes",
            "admin_letters",
            "admin_templates",
            "admin_payments",
        ):
            response = self.client.get(reverse(route_name))
            self.assertEqual(response.status_code, 200)

        reset_response = self.client.get(
            reverse("admin_user_password_reset", args=[user.pk])
        )
        self.assertEqual(reset_response.status_code, 200)
        self.assertContains(reset_response, "Réinitialiser le mot de passe")

        reset_response = self.client.post(
            reverse("admin_user_password_reset", args=[user.pk]),
            {
                "new_password1": "NouveauMotDePasse123!",
                "new_password2": "NouveauMotDePasse123!",
            },
        )
        self.assertEqual(reset_response.status_code, 302)
        user.refresh_from_db()
        self.assertTrue(user.check_password("NouveauMotDePasse123!"))

import os

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Create or update the deployment superuser from environment variables."

    def handle(self, *args, **options):
        username = os.environ.get("ADMIN_USERNAME", "").strip()
        email = os.environ.get("ADMIN_EMAIL", "").strip()
        password = os.environ.get("ADMIN_PASSWORD", "")

        if not username or not email or not password:
            self.stdout.write(
                self.style.WARNING(
                    "Bootstrap administrateur ignoré : variables "
                    "ADMIN_USERNAME, ADMIN_EMAIL et ADMIN_PASSWORD requises."
                )
            )
            return

        user, created = User.objects.get_or_create(
            username=username,
            defaults={
                "email": email,
                "is_staff": True,
                "is_superuser": True,
                "is_active": True,
            },
        )

        changed = False
        if not user.is_staff:
            user.is_staff = True
            changed = True
        if not user.is_superuser:
            user.is_superuser = True
            changed = True
        if not user.is_active:
            user.is_active = True
            changed = True
        if user.email != email:
            user.email = email
            changed = True

        user.set_password(password)
        user.save()

        if created:
            message = "Superadministrateur de déploiement créé."
        elif changed:
            message = "Superadministrateur de déploiement mis à jour."
        else:
            message = "Superadministrateur de déploiement vérifié."
        self.stdout.write(self.style.SUCCESS(message))

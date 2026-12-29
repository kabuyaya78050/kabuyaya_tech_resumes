
from django.urls import path
from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("administration/", views.admin_dashboard, name="admin_dashboard"),
    path(
        "administration/utilisateurs/",
        views.admin_users,
        name="admin_users",
    ),
    path(
        "administration/cv/",
        views.admin_resumes,
        name="admin_resumes",
    ),
    path(
        "administration/lettres/",
        views.admin_letters,
        name="admin_letters",
    ),
    path(
        "administration/modeles/",
        views.admin_templates,
        name="admin_templates",
    ),
    path(
        "administration/paiements/",
        views.admin_payments,
        name="admin_payments",
    ),
]

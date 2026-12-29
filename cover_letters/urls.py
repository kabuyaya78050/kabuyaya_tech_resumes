
from django.urls import path
from . import views

urlpatterns = [
    path("", views.letter_list, name="letter_list"),
    path("create/", views.letter_create, name="letter_create"),
    path("templates/", views.template_gallery, name="letter_template_gallery"),
    path(
        "templates/<slug:slug>/use/",
        views.use_template,
        name="letter_template_use",
    ),
    path("<int:pk>/edit/", views.letter_edit, name="letter_edit"),
    path("<int:pk>/delete/", views.letter_delete, name="letter_delete"),
    path(
    "<int:pk>/download/",
    views.letter_download,
    name="letter_download"
),
]

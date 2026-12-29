
from django.urls import path
from . import views

urlpatterns = [
    path("", views.resume_list, name="resume_list"),

    path("create/", views.resume_create, name="resume_create"),

    path("<int:pk>/edit/", views.resume_edit, name="resume_edit"),

    path("<int:pk>/delete/", views.resume_delete, name="resume_delete"),

    path("<int:pk>/duplicate/", views.resume_duplicate, name="resume_duplicate"),
    path(
        "<int:pk>/download/",
        views.resume_download,
        name="resume_download",
    ),
    path(
        "<int:pk>/preview/",
        views.resume_preview,
        name="resume_preview",
    ),
    path(
        "<int:pk>/templates/",
        views.template_gallery,
        name="template_gallery",
    ),
    path(
        "<int:pk>/templates/<int:template_id>/select/",
        views.select_template,
        name="select_template",
    ),
]

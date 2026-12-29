from django.contrib import admin
from .models import CoverLetter, CoverLetterTemplate


@admin.register(CoverLetterTemplate)
class CoverLetterTemplateAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "category", "is_active")
    list_filter = ("category", "is_active")
    search_fields = ("name", "description")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(CoverLetter)
class CoverLetterAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "user",
        "company_name",
        "position",
        "created_at",
    )

    search_fields = (
        "title",
        "company_name",
        "position",
    )
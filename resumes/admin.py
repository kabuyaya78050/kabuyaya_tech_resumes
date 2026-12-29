from django.contrib import admin

from .models import (
    Resume,
    ResumeTemplate,
    Education,
    Experience,
    Skill,
    Language,
    Certification,
    Interest,
    Reference,
)


@admin.register(Resume)
class ResumeAdmin(admin.ModelAdmin):
    list_display = (
        "full_name",
        "title",
        "user",
        "status",
        "updated_at",
    )

    search_fields = (
        "full_name",
        "email",
        "title",
    )

    list_filter = ("status", "created_at")


@admin.register(ResumeTemplate)
class ResumeTemplateAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "is_active")
    prepopulated_fields = {"slug": ("name",)}


admin.site.register([
    Education,
    Experience,
    Skill,
    Language,
    Certification,
    Interest,
    Reference,
])

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render

from .forms import (
    CertificationFormSet,
    EducationFormSet,
    EntrepreneurialExperienceFormSet,
    ExperienceFormSet,
    InterestFormSet,
    LanguageFormSet,
    ReferenceFormSet,
    ResumeForm,
    SkillFormSet,
)
from .models import Resume, ResumeTemplate
from .services.pdf_generator import generate_pdf
from payments.services.subscriptions import (
    can_download_premium_pdf,
    has_active_premium_access,
)


RESUME_FORMSETS = (
    ("skills", "Compétences", SkillFormSet),
    ("educations", "Formation", EducationFormSet),
    ("experiences", "Expérience professionnelle", ExperienceFormSet),
    (
        "entrepreneurial_experiences",
        "Expériences entrepreneuriales et initiatives personnelles",
        EntrepreneurialExperienceFormSet,
    ),
    ("languages", "Langues", LanguageFormSet),
    ("certifications", "Certifications", CertificationFormSet),
    ("interests", "Centres d'intérêt", InterestFormSet),
    ("references", "Références", ReferenceFormSet),
)


def formset_has_deleted_form(formset):
    prefix = formset.prefix
    management_data = formset.data if hasattr(formset, "data") else {}
    if f"{prefix}-TOTAL_FORMS" not in management_data:
        return False

    for index in range(len(formset.forms)):
        if management_data.get(f"{prefix}-{index}-DELETE"):
            return True
    return False


def formset_has_content(formset):
    prefix = formset.prefix
    management_data = formset.data if hasattr(formset, "data") else {}
    if f"{prefix}-TOTAL_FORMS" not in management_data:
        return False

    content_fields = {
        "skills": ("name",),
        "educations": ("institution", "diploma", "start_date"),
        "experiences": ("company", "position", "start_date"),
        "entrepreneurial_experiences": ("description",),
        "languages": ("name",),
        "certifications": ("name",),
        "interests": ("name",),
        "references": ("full_name", "position"),
    }

    for index, form in enumerate(formset.forms):
        delete_value = form.data.get(f"{prefix}-{index}-DELETE")
        if delete_value:
            continue
        for field_name in content_fields[prefix]:
            field_value = form.data.get(f"{prefix}-{index}-{field_name}")
            if field_value and str(field_value).strip():
                return True

    return False


def optional_formset_is_valid(formset):
    if not formset_has_content(formset) and not formset_has_deleted_form(formset):
        return True
    return formset.is_valid()


@login_required
def resume_list(request):
    resumes = Resume.objects.filter(user=request.user)
    return render(
        request,
        "resumes/list.html",
        {
            "resumes": resumes,
            "premium_active": has_active_premium_access(request.user),
        },
    )


@login_required
def resume_create(request):
    resume = Resume()
    if request.method == "POST":
        form = ResumeForm(request.POST, request.FILES, instance=resume)
        bound_formsets = [
            (
                name,
                label,
                formset_class(request.POST, request.FILES, instance=resume),
            )
            for name, label, formset_class in RESUME_FORMSETS
        ]
        form_valid = form.is_valid()
        formsets_valid = [
            optional_formset_is_valid(formset)
            for _, _, formset in bound_formsets
        ]

        if form_valid and all(formsets_valid):
            with transaction.atomic():
                resume = form.save(commit=False)
                resume.user = request.user
                resume.save()
                for _, _, formset in bound_formsets:
                    if formset_has_content(formset) or formset_has_deleted_form(formset):
                        formset.save()
            messages.success(request, "Votre CV a été créé.")
            return redirect("resume_edit", pk=resume.pk)
    else:
        form = ResumeForm(instance=resume)
        bound_formsets = [
            (name, label, formset_class(instance=resume))
            for name, label, formset_class in RESUME_FORMSETS
        ]

    return render(
        request,
        "resumes/editor.html",
        {
            "resume": resume,
            "form": form,
            "formsets": bound_formsets,
            "premium_active": has_active_premium_access(request.user),
        },
    )


@login_required
def resume_edit(request, pk):
    resume = get_object_or_404(Resume, pk=pk, user=request.user)

    if request.method == "POST":
        form = ResumeForm(request.POST, request.FILES, instance=resume)
        bound_formsets = [
            (
                name,
                label,
                formset_class(request.POST, request.FILES, instance=resume),
            )
            for name, label, formset_class in RESUME_FORMSETS
        ]

        form_valid = form.is_valid()
        formsets_valid = [
            optional_formset_is_valid(formset)
            for _, _, formset in bound_formsets
        ]

        if form_valid and all(formsets_valid):
            with transaction.atomic():
                form.save()
                for _, _, formset in bound_formsets:
                    if formset_has_content(formset) or formset_has_deleted_form(formset):
                        formset.save()
            messages.success(request, "Votre CV a été mis à jour.")
            return redirect("resume_edit", pk=resume.pk)
    else:
        form = ResumeForm(instance=resume)
        bound_formsets = [
            (name, label, formset_class(instance=resume))
            for name, label, formset_class in RESUME_FORMSETS
        ]

    return render(
        request,
        "resumes/editor.html",
        {
            "resume": resume,
            "form": form,
            "formsets": bound_formsets,
            "premium_active": has_active_premium_access(request.user),
        },
    )


@login_required
def resume_delete(request, pk):
    resume = get_object_or_404(Resume, pk=pk, user=request.user)

    if request.method == "POST":
        resume.delete()
        messages.success(request, "Votre CV a été supprimé.")
        return redirect("resume_list")

    return render(
        request,
        "resumes/confirm_delete.html",
        {"resume": resume},
    )


@login_required
def resume_duplicate(request, pk):
    resume = get_object_or_404(Resume, pk=pk, user=request.user)

    if request.method == "POST":
        with transaction.atomic():
            duplicated = Resume.objects.create(
                user=resume.user,
                template=resume.template,
                title=f"{resume.title} (copie)",
                full_name=resume.full_name,
                post_name=resume.post_name,
                profession=resume.profession,
                email=resume.email,
                phone=resume.phone,
                address=resume.address,
                city=resume.city,
                sex=resume.sex,
                birth_date=resume.birth_date,
                birth_place=resume.birth_place,
                nationality=resume.nationality,
                marital_status=resume.marital_status,
                photo=resume.photo,
                profile=resume.profile,
                personal_experience=resume.personal_experience,
                special_requirements=resume.special_requirements,
                declaration_enabled=resume.declaration_enabled,
                declaration_text=resume.declaration_text,
                declaration_city=resume.declaration_city,
                declaration_date=resume.declaration_date,
                website=resume.website,
                linkedin=resume.linkedin,
                github=resume.github,
                status=resume.status,
            )

            related_fields = (
                "educations",
                "experiences",
                "entrepreneurial_experiences",
                "skills",
                "languages",
                "certifications",
                "interests",
                "references",
            )
            for related_name in related_fields:
                for item in getattr(resume, related_name).all():
                    item.pk = None
                    item.resume = duplicated
                    item.save(force_insert=True)

        messages.success(request, "Votre CV a été dupliqué.")
        return redirect("resume_edit", pk=duplicated.pk)

    return render(
        request,
        "resumes/confirm_duplicate.html",
        {"resume": resume},
    )


@login_required
def resume_download(request, pk):

    resume = get_object_or_404(
        Resume,
        pk=pk,
        user=request.user
    )

    if not can_download_premium_pdf(request.user):
        messages.info(
            request,
            "Choisissez une offre pour télécharger votre CV en PDF.",
        )
        return redirect("payment_offers")

    if not resume.template or not resume.template.is_active:
        messages.error(
            request,
            "Veuillez choisir un modèle actif."
        )
        return redirect("resume_edit", pk=resume.pk)

    template_name = (
        f"resumes/pdf/{resume.template.slug}.html"
    )

    return generate_pdf(
        template_name,
        {"resume": resume},
        f"CV_{resume.full_name}"
    )


@login_required
def resume_preview(request, pk):
    resume = get_object_or_404(
        Resume.objects.select_related("template"),
        pk=pk,
        user=request.user,
    )

    if not has_active_premium_access(request.user):
        messages.info(
            request,
            "Un abonnement Premium actif est nécessaire pour prévisualiser vos PDF.",
        )
        return redirect("payment_offers")

    if not resume.template or not resume.template.is_active:
        messages.error(request, "Veuillez choisir un modèle actif.")
        return redirect("template_gallery", pk=resume.pk)

    return generate_pdf(
        f"resumes/pdf/{resume.template.slug}.html",
        {"resume": resume},
        f"CV_{resume.full_name}",
        as_attachment=False,
    )


@login_required
def template_gallery(request, pk):

    resume = get_object_or_404(
        Resume,
        pk=pk,
        user=request.user
    )

    templates = ResumeTemplate.objects.filter(
        is_active=True
    )

    return render(
        request,
        "resumes/templates_gallery.html",
        {
            "resume": resume,
            "templates": templates,
        }
    )


@login_required
def select_template(request, pk, template_id):

    if request.method != "POST":
        return redirect("template_gallery", pk=pk)

    resume = get_object_or_404(
        Resume,
        pk=pk,
        user=request.user
    )

    template = get_object_or_404(
        ResumeTemplate,
        pk=template_id,
        is_active=True
    )

    resume.template = template
    resume.save(update_fields=["template", "updated_at"])

    messages.success(
        request,
        "Votre modèle a été sélectionné."
    )

    return redirect("resume_edit", pk=resume.pk)

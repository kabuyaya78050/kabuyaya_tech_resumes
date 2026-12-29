
from django.shortcuts import (
    render,
    redirect,
    get_object_or_404
)

from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.urls import reverse

from resumes.services.pdf_generator import generate_pdf
from payments.services.subscriptions import can_download_premium_pdf

from .models import CoverLetter, CoverLetterTemplate
from .forms import CoverLetterForm


@login_required
def letter_list(request):

    letters = CoverLetter.objects.filter(
        user=request.user
    )

    return render(
        request,
        "cover_letters/list.html",
        {"letters": letters}
    )


@login_required
def template_gallery(request):
    templates = CoverLetterTemplate.objects.filter(is_active=True)
    return render(
        request,
        "cover_letters/templates_gallery.html",
        {"templates": templates},
    )


@login_required
def use_template(request, slug):
    if request.method != "POST":
        return redirect("letter_template_gallery")

    template = get_object_or_404(
        CoverLetterTemplate,
        slug=slug,
        is_active=True,
    )
    return redirect(f"{reverse('letter_create')}?template={template.slug}")


@login_required
def letter_create(request):
    template = None
    template_slug = request.GET.get("template")
    if not template_slug:
        template_slug = request.POST.get("template")
    if template_slug:
        template = CoverLetterTemplate.objects.filter(
            slug=template_slug,
            is_active=True,
        ).first()

    if request.method == "POST":

        form = CoverLetterForm(request.POST, user=request.user)

        if form.is_valid():

            letter = form.save(commit=False)
            letter.user = request.user
            letter.template = template
            letter.save()

            messages.success(
                request,
                "Votre lettre a été enregistrée."
            )

            return redirect("letter_list")

    else:
        initial = {}
        if template:
            initial = {
                "title": template.name,
                "subject": "Candidature au poste de [INTITULE DU POSTE]",
                "content": template.content_template,
            }
        form = CoverLetterForm(user=request.user, initial=initial)

    return render(
        request,
        "cover_letters/form.html",
        {"form": form, "template": template},
    )


@login_required
def letter_edit(request, pk):

    letter = get_object_or_404(
        CoverLetter,
        pk=pk,
        user=request.user
    )

    if request.method == "POST":

        form = CoverLetterForm(
            request.POST,
            instance=letter,
            user=request.user,
        )

        if form.is_valid():
            form.save()
            messages.success(
                request,
                "Lettre mise à jour."
            )
            return redirect("letter_list")

    else:
        form = CoverLetterForm(instance=letter, user=request.user)

    return render(
        request,
        "cover_letters/form.html",
        {"form": form}
    )


@login_required
def letter_delete(request, pk):

    letter = get_object_or_404(
        CoverLetter,
        pk=pk,
        user=request.user
    )

    if request.method == "POST":
        letter.delete()
        return redirect("letter_list")

    return render(
        request,
        "cover_letters/confirm_delete.html",
        {"letter": letter}
    )

@login_required
def letter_download(request, pk):

    letter = get_object_or_404(
        CoverLetter,
        pk=pk,
        user=request.user
    )

    if not can_download_premium_pdf(request.user):
        messages.info(
            request,
            "Choisissez une offre pour télécharger votre lettre en PDF.",
        )
        return redirect("payment_offers")

    return generate_pdf(
        "cover_letters/pdf/letter.html",
        {"letter": letter},
        f"Lettre_{letter.title}"
    )

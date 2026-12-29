
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.forms import SetPasswordForm
from django.contrib.auth.models import User
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from cover_letters.models import CoverLetter, CoverLetterTemplate
from payments.models import Payment, PremiumOffer, Subscription
from resumes.models import Resume
from resumes.models import ResumeTemplate


def home(request):
    return render(request, "core/home.html")


@login_required
def dashboard(request):
    resumes = Resume.objects.filter(
        user=request.user
    )

    letters = CoverLetter.objects.filter(
        user=request.user
    )

    context = {
        "resumes": resumes,
        "letters": letters,
        "resume_count": resumes.count(),
        "letter_count": letters.count(),
    }

    return render(
        request,
        "dashboard/index.html",
        context
    )


staff_required = user_passes_test(
    lambda user: user.is_active and user.is_staff,
    login_url="login",
)


@staff_required
def admin_dashboard(request):
    context = {
        "user_count": User.objects.count(),
        "resume_count": Resume.objects.count(),
        "letter_count": CoverLetter.objects.count(),
        "resume_template_count": ResumeTemplate.objects.count(),
        "letter_template_count": CoverLetterTemplate.objects.count(),
        "payment_count": Payment.objects.count(),
        "subscription_count": Subscription.objects.count(),
        "offer_count": PremiumOffer.objects.count(),
        "recent_users": User.objects.order_by("-date_joined")[:5],
        "recent_resumes": Resume.objects.select_related(
            "user",
            "template",
        ).order_by("-updated_at")[:5],
        "recent_letters": CoverLetter.objects.select_related(
            "user",
            "template",
        ).order_by("-updated_at")[:5],
        "recent_payments": Payment.objects.select_related(
            "user",
            "offer",
        ).order_by("-created_at")[:5],
    }
    return render(request, "admin/dashboard.html", context)


@staff_required
def admin_users(request):
    query = request.GET.get("q", "").strip()
    users = User.objects.order_by("-date_joined")
    if query:
        users = users.filter(
            Q(username__icontains=query)
            | Q(first_name__icontains=query)
            | Q(last_name__icontains=query)
            | Q(email__icontains=query)
        )
    return render(
        request,
        "admin/management.html",
        {
            "section": "users",
            "title": "Utilisateurs",
            "query": query,
            "objects": users[:100],
            "django_admin_url": reverse("admin:auth_user_changelist"),
        },
    )


@staff_required
def admin_user_password_reset(request, user_id):
    target_user = get_object_or_404(User, pk=user_id)
    if target_user.is_staff and not request.user.is_superuser:
        raise PermissionDenied

    if request.method == "POST":
        form = SetPasswordForm(target_user, request.POST)
        if form.is_valid():
            form.save()
            messages.success(
                request,
                f"Le mot de passe de {target_user.username} a été réinitialisé.",
            )
            return redirect("admin_users")
    else:
        form = SetPasswordForm(target_user)

    return render(
        request,
        "admin/password_reset.html",
        {
            "target_user": target_user,
            "form": form,
        },
    )


@staff_required
def admin_resumes(request):
    query = request.GET.get("q", "").strip()
    resumes = Resume.objects.select_related("user", "template").order_by(
        "-updated_at"
    )
    if query:
        resumes = resumes.filter(
            Q(title__icontains=query)
            | Q(full_name__icontains=query)
            | Q(email__icontains=query)
            | Q(user__username__icontains=query)
        )
    return render(
        request,
        "admin/management.html",
        {
            "section": "resumes",
            "title": "CV",
            "query": query,
            "objects": resumes[:100],
            "django_admin_url": reverse("admin:resumes_resume_changelist"),
        },
    )


@staff_required
def admin_letters(request):
    query = request.GET.get("q", "").strip()
    letters = CoverLetter.objects.select_related(
        "user",
        "template",
    ).order_by("-updated_at")
    if query:
        letters = letters.filter(
            Q(title__icontains=query)
            | Q(company_name__icontains=query)
            | Q(position__icontains=query)
            | Q(user__username__icontains=query)
        )
    return render(
        request,
        "admin/management.html",
        {
            "section": "letters",
            "title": "Lettres de motivation",
            "query": query,
            "objects": letters[:100],
            "django_admin_url": reverse(
                "admin:cover_letters_coverletter_changelist"
            ),
        },
    )


@staff_required
def admin_templates(request):
    query = request.GET.get("q", "").strip()
    resume_templates = ResumeTemplate.objects.order_by("name")
    letter_templates = CoverLetterTemplate.objects.order_by("name")
    if query:
        resume_templates = resume_templates.filter(
            Q(name__icontains=query) | Q(description__icontains=query)
        )
        letter_templates = letter_templates.filter(
            Q(name__icontains=query) | Q(description__icontains=query)
        )
    return render(
        request,
        "admin/management.html",
        {
            "section": "templates",
            "title": "Modèles",
            "query": query,
            "resume_templates": resume_templates[:100],
            "letter_templates": letter_templates[:100],
            "django_admin_url": reverse(
                "admin:resumes_resumetemplate_changelist"
            ),
        },
    )


@staff_required
def admin_payments(request):
    query = request.GET.get("q", "").strip()
    payments = Payment.objects.select_related("user", "offer").order_by(
        "-created_at"
    )
    subscriptions = Subscription.objects.select_related(
        "user",
        "offer",
    ).order_by("-created_at")
    offers = PremiumOffer.objects.order_by("sort_order", "name")
    if query:
        payments = payments.filter(
            Q(reference__icontains=query)
            | Q(user__username__icontains=query)
            | Q(user__email__icontains=query)
            | Q(offer__name__icontains=query)
        )
        subscriptions = subscriptions.filter(
            Q(user__username__icontains=query)
            | Q(user__email__icontains=query)
            | Q(offer__name__icontains=query)
        )
        offers = offers.filter(
            Q(name__icontains=query) | Q(description__icontains=query)
        )
    return render(
        request,
        "admin/management.html",
        {
            "section": "payments",
            "title": "Paiements et abonnements",
            "query": query,
            "payments": payments[:100],
            "subscriptions": subscriptions[:100],
            "offers": offers[:100],
            "django_admin_url": reverse("admin:payments_payment_changelist"),
        },
    )

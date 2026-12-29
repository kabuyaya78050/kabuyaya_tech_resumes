
import os
import hashlib
from datetime import timedelta

from django.contrib.auth import login
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.forms import SetPasswordForm
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.contrib import messages
from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db.models import Q
from django.db import transaction
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.crypto import constant_time_compare
from django.utils import timezone

from cover_letters.models import CoverLetter, CoverLetterTemplate
from core.models import AdminSetupAttempt
from payments.models import Payment, PremiumOffer, Subscription
from resumes.models import Resume
from resumes.models import ResumeTemplate


def home(request):
    return render(request, "core/home.html")


def setup_admin(request):
    if User.objects.filter(is_superuser=True).exists():
        raise Http404

    setup_token = os.environ.get("ADMIN_SETUP_TOKEN", "").strip()
    if len(setup_token) < 32:
        raise Http404

    if not request.is_secure() and not os.environ.get("DJANGO_DEBUG", "").lower() in {
        "1",
        "true",
        "yes",
    }:
        raise Http404

    ip_address = (
        request.META.get("HTTP_X_FORWARDED_FOR", "")
        .split(",", 1)[0]
        .strip()
        or request.META.get("REMOTE_ADDR", "unknown")
    )
    attempt_key = hashlib.sha256(
        f"{ip_address}:{settings.SECRET_KEY}".encode()
    ).hexdigest()

    if request.method == "POST":
        with transaction.atomic():
            setup_lock, _ = AdminSetupAttempt.objects.select_for_update().get_or_create(
                key="__global_setup_lock__"
            )
            if User.objects.filter(is_superuser=True).exists():
                raise Http404

            attempt, _ = AdminSetupAttempt.objects.select_for_update().get_or_create(
                key=attempt_key
            )
            if attempt.locked_until and attempt.locked_until > timezone.now():
                return HttpResponse(
                    "Trop de tentatives. Réessayez plus tard.",
                    status=429,
                )
            if attempt.locked_until and attempt.locked_until <= timezone.now():
                attempt.attempts = 0
                attempt.locked_until = None
                attempt.save(update_fields=["attempts", "locked_until", "updated_at"])

        submitted_token = request.POST.get("setup_token", "")
        username = request.POST.get("username", "").strip()
        email = request.POST.get("email", "").strip()
        password = request.POST.get("password", "")
        password_confirm = request.POST.get("password_confirm", "")

        errors = []
        if not constant_time_compare(submitted_token, setup_token):
            with transaction.atomic():
                attempt, _ = AdminSetupAttempt.objects.select_for_update().get_or_create(
                    key=attempt_key
                )
                attempt.attempts += 1
                if attempt.attempts >= 5:
                    attempt.locked_until = timezone.now() + timedelta(minutes=15)
                attempt.save(update_fields=["attempts", "locked_until", "updated_at"])
            errors.append("Jeton de configuration incorrect.")
        if not username:
            errors.append("Le nom d'utilisateur est obligatoire.")
        elif User.objects.filter(username=username).exists():
            errors.append("Ce nom d'utilisateur existe déjà.")
        else:
            try:
                User._meta.get_field("username").run_validators(username)
            except ValidationError as exc:
                errors.extend(exc.messages)
        if not email:
            errors.append("L'adresse e-mail est obligatoire.")
        else:
            try:
                validate_email(email)
            except ValidationError:
                errors.append("Adresse e-mail invalide.")
        if password != password_confirm:
            errors.append("Les mots de passe ne correspondent pas.")
        try:
            validate_password(password)
        except ValidationError as exc:
            errors.extend(exc.messages)

        if not errors:
            with transaction.atomic():
                setup_lock, _ = AdminSetupAttempt.objects.select_for_update().get_or_create(
                    key="__global_setup_lock__"
                )
                if User.objects.filter(is_superuser=True).exists():
                    raise Http404
                user = User.objects.create_superuser(
                    username=username,
                    email=email,
                    password=password,
                )
                AdminSetupAttempt.objects.filter(key=attempt_key).delete()
            login(request, user)
            messages.success(
                request,
                "Votre compte administrateur a été créé.",
            )
            return redirect("admin_dashboard")

        context = {
            "errors": errors,
            "username": username,
            "email": email,
        }
    else:
        context = {}

    return render(request, "admin/setup.html", context)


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

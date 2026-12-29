import logging
import uuid
from decimal import Decimal
from urllib.parse import urljoin, urlsplit

from django.conf import settings
from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import PaymentInitiationForm, RefundForm
from .models import (
    Payment,
    PremiumOffer,
    Refund,
    Subscription,
)
from .services.labpay import (
    LabPayAPIError,
    LabPayClient,
    LabPayConnectionError,
    LabPayError,
)
from .services.subscriptions import (
    ProviderPayloadError,
    apply_payment_data,
    apply_refund_data,
)

logger = logging.getLogger(__name__)


def offer_list(request):
    offers = PremiumOffer.objects.filter(is_active=True)
    return render(
        request,
        "payments/offers.html",
        {
            "offers": offers,
            "mobile_money_payments_enabled": (
                settings.MOBILE_MONEY_PAYMENTS_ENABLED
            ),
        },
    )


def _callback_url():
    base_url = settings.LABPAY_CALLBACK_BASE_URL
    parsed = urlsplit(base_url)
    if (
        parsed.scheme != "https"
        or not parsed.netloc
        or parsed.query
        or parsed.fragment
        or parsed.username
        or parsed.password
    ):
        raise LabPayError(
            "Configurez LABPAY_CALLBACK_BASE_URL avec une adresse HTTPS publique."
        )
    return urljoin(
        f"{base_url.rstrip('/')}/",
        reverse("labpay_webhook").lstrip("/"),
    )


def _get_active_providers(client, currency):
    providers = client.list_providers(country="COD", operation="deposit")
    available = []
    for provider in providers:
        rules = provider.get("currencies")
        currency_rules = rules.get(currency) if isinstance(rules, dict) else None
        if (
            isinstance(currency_rules, dict)
            and currency_rules.get("status") != "CLOSED"
            and isinstance(provider.get("provider"), str)
            and (
                isinstance(provider.get("name_displayed_to_customer"), str)
                or isinstance(provider.get("name"), str)
            )
        ):
            available.append(provider)
    return available


@login_required
def initiate_payment(request, offer_id):
    offer = get_object_or_404(
        PremiumOffer,
        pk=offer_id,
        is_active=True,
    )
    if not settings.MOBILE_MONEY_PAYMENTS_ENABLED:
        messages.info(
            request,
            "L'accès aux nouvelles offres Premium est temporairement suspendu.",
        )
        return redirect("payment_offers")

    client = None
    providers = []
    provider_error = ""
    try:
        client = LabPayClient()
        providers = _get_active_providers(client, offer.currency)
    except LabPayError as error:
        provider_error = str(error)
        logger.warning("Unable to load LabPay providers: %s", error)

    form = PaymentInitiationForm(
        request.POST or None,
        providers=providers,
        currency=offer.currency,
    )
    if request.method == "POST":
        if offer.price is None or offer.price <= 0:
            form.add_error(None, "Cette offre n'a pas encore de prix configuré.")
        elif provider_error:
            form.add_error(None, provider_error)
        elif not providers:
            form.add_error(
                None,
                "Aucun opérateur n'est actuellement disponible pour cette devise.",
            )
        elif form.is_valid():
            try:
                callback_url = _callback_url()
                if not settings.LABPAY_WEBHOOK_SECRET:
                    raise LabPayError(
                        "Configurez LABPAY_WEBHOOK_SECRET avant d'accepter des paiements."
                    )
            except LabPayError as error:
                form.add_error(None, str(error))
            else:
                existing_payment = Payment.objects.filter(
                    user=request.user,
                    offer=offer,
                    status=Payment.Status.PENDING,
                ).first()
                if existing_payment:
                    messages.info(
                        request,
                        "Un paiement pour cette offre est déjà en attente.",
                    )
                    return redirect(
                        "payment_detail",
                        payment_id=existing_payment.pk,
                    )

                selected_provider = next(
                    item
                    for item in providers
                    if item["provider"] == form.cleaned_data["operator"]
                )
                provider_name = (
                    selected_provider.get("name_displayed_to_customer")
                    or selected_provider["name"]
                )
                try:
                    with transaction.atomic():
                        subscription = Subscription.objects.create(
                            user=request.user,
                            offer=offer,
                        )
                        payment = Payment.objects.create(
                            user=request.user,
                            offer=offer,
                            subscription=subscription,
                            reference=f"KCV-{uuid.uuid4().hex}",
                            provider_code=selected_provider["provider"],
                            provider_name=provider_name,
                            phone_last4=form.cleaned_data["phone"][-4:],
                            amount=offer.price,
                            currency=offer.currency,
                            mode=settings.LABPAY_MODE,
                        )
                except IntegrityError:
                    existing_payment = Payment.objects.filter(
                        user=request.user,
                        offer=offer,
                        status=Payment.Status.PENDING,
                    ).first()
                    if existing_payment:
                        return redirect(
                            "payment_detail",
                            payment_id=existing_payment.pk,
                        )
                    raise

                payment.submitted_at = timezone.now()
                payment.save(update_fields=["submitted_at", "updated_at"])
                try:
                    response = client.create_deposit(
                        amount=format(payment.amount, "f"),
                        currency=payment.currency,
                        phone=form.cleaned_data["phone"],
                        provider=payment.provider_code,
                        reference=payment.reference,
                        callback_url=callback_url,
                        customer_message="KABUYAYA Premium",
                        metadata={"payment_id": str(payment.pk)},
                    )
                    data = response.get("data")
                    if isinstance(data, dict):
                        if data.get("status") in {"completed", "failed"}:
                            provider_id = data.get("id")
                            if not isinstance(provider_id, str) or not provider_id:
                                raise ProviderPayloadError(
                                    "La réponse LabPay ne contient pas d'identifiant de paiement."
                                )
                            data = client.get_payment(provider_id)
                        payment = apply_payment_data(payment, data)
                    else:
                        messages.warning(
                            request,
                            "LabPay n'a pas encore confirmé le statut. Consultez le suivi avant de réessayer.",
                        )
                except LabPayAPIError as error:
                    if isinstance(error.data, dict):
                        try:
                            payment = apply_payment_data(payment, error.data)
                        except ProviderPayloadError:
                            logger.exception(
                                "LabPay returned an invalid payment payload for %s",
                                payment.reference,
                            )
                            messages.error(
                                request,
                                "La réponse du prestataire n'a pas pu être vérifiée. Le paiement reste en attente.",
                            )
                    elif error.status_code in {401, 403, 422}:
                        _mark_payment_failed(payment, error.code, str(error))
                        messages.error(request, str(error))
                    else:
                        logger.warning(
                            "LabPay response is inconclusive for %s: %s",
                            payment.reference,
                            error,
                        )
                        messages.warning(
                            request,
                            "Le résultat de la demande est incertain. Vérifiez son état avant toute nouvelle tentative.",
                        )
                except (LabPayConnectionError, ProviderPayloadError) as error:
                    logger.warning(
                        "Payment remains pending after uncertain LabPay response %s: %s",
                        payment.reference,
                        error,
                    )
                    messages.warning(
                        request,
                        "La confirmation est en attente. Consultez l'état du paiement avant toute nouvelle tentative.",
                    )
                except LabPayError as error:
                    logger.error(
                        "LabPay error for payment %s: %s",
                        payment.reference,
                        error,
                    )
                    messages.error(request, str(error))

                return redirect("payment_detail", payment_id=payment.pk)

    return render(
        request,
        "payments/initiate.html",
        {
            "offer": offer,
            "form": form,
            "provider_error": provider_error,
        },
    )


def _mark_payment_failed(payment, code, message):
    with transaction.atomic():
        payment = Payment.objects.select_for_update().select_related(
            "subscription"
        ).get(pk=payment.pk)
        if payment.status != Payment.Status.PENDING:
            return payment
        payment.status = Payment.Status.FAILED
        payment.failure_code = str(code)[:80]
        payment.failure_message = str(message)[:255]
        payment.completed_at = timezone.now()
        payment.save()
        subscription = payment.subscription
        subscription.status = Subscription.Status.CANCELLED
        subscription.save(update_fields=["status", "updated_at"])
        return payment


@login_required
def payment_detail(request, payment_id):
    payments = Payment.objects.select_related("offer", "subscription")
    if not request.user.is_staff:
        payments = payments.filter(user=request.user)
    payment = get_object_or_404(payments, pk=payment_id)
    refund_form = RefundForm() if request.user.is_staff else None
    return render(
        request,
        "payments/detail.html",
        {
            "payment": payment,
            "refund_form": refund_form,
        },
    )


@login_required
@require_POST
def synchronize_payment(request, payment_id):
    payment = get_object_or_404(
        Payment,
        pk=payment_id,
        user=request.user,
    )
    if payment.status != Payment.Status.PENDING:
        messages.info(request, "Ce paiement a déjà un statut final.")
        return redirect("payment_detail", payment_id=payment.pk)

    try:
        client = LabPayClient()
        data = client.sync_payment(payment.provider_payment_id) if (
            payment.provider_payment_id
        ) else client.find_payment_by_reference(payment.reference)
        if data and not payment.provider_payment_id:
            provider_id = data.get("id")
            if isinstance(provider_id, str):
                data = client.sync_payment(provider_id)
        if data is None:
            messages.info(
                request,
                "LabPay ne trouve pas encore cette référence. Le paiement reste en attente.",
            )
        else:
            apply_payment_data(payment, data)
            messages.success(request, "Le statut a été vérifié auprès de LabPay.")
    except (LabPayError, ProviderPayloadError) as error:
        logger.warning(
            "Unable to synchronize payment %s: %s",
            payment.reference,
            error,
        )
        messages.error(request, str(error))
    return redirect("payment_detail", payment_id=payment.pk)


@login_required
def payment_history(request):
    payments = (
        Payment.objects.filter(user=request.user)
        .select_related("offer", "subscription")
    )
    return render(
        request,
        "payments/history.html",
        {"payments": payments},
    )


@login_required
def subscription_list(request):
    now = timezone.now()
    Subscription.objects.filter(
        user=request.user,
        status=Subscription.Status.ACTIVE,
        ends_at__lte=now,
    ).update(status=Subscription.Status.EXPIRED, updated_at=now)
    subscriptions = Subscription.objects.filter(
        user=request.user
    ).select_related("offer")
    return render(
        request,
        "payments/subscriptions.html",
        {"subscriptions": subscriptions},
    )


@staff_member_required
@require_POST
def request_refund(request, payment_id):
    payment = get_object_or_404(
        Payment.objects.select_related("offer"),
        pk=payment_id,
    )
    form = RefundForm(request.POST)
    if (
        payment.status != Payment.Status.SUCCESSFUL
        or not payment.provider_payment_id
    ):
        messages.error(request, "Seul un paiement confirmé peut être remboursé.")
        return redirect("payment_detail", payment_id=payment.pk)

    refunded = payment.refunds.filter(
        status=Refund.Status.SUCCESSFUL
    ).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
    remaining = payment.amount - refunded
    if not form.is_valid() or form.cleaned_data["amount"] > remaining:
        messages.error(
            request,
            "Le montant du remboursement est invalide ou dépasse le solde remboursable.",
        )
        return redirect("payment_detail", payment_id=payment.pk)

    try:
        client = LabPayClient()
        callback_url = _callback_url()
    except LabPayError as error:
        messages.error(request, str(error))
        return redirect("payment_detail", payment_id=payment.pk)

    try:
        with transaction.atomic():
            refund = Refund.objects.create(
                payment=payment,
                reference=f"KRF-{uuid.uuid4().hex}",
                amount=form.cleaned_data["amount"],
            )
    except IntegrityError:
        messages.info(
            request,
            "Un remboursement de ce paiement est déjà en cours.",
        )
        return redirect("payment_detail", payment_id=payment.pk)

    try:
        response = client.create_refund(
            payment_id=payment.provider_payment_id,
            amount=format(refund.amount, "f"),
            reference=refund.reference,
            callback_url=callback_url,
        )
        data = response.get("data")
        if not isinstance(data, dict):
            raise LabPayError(
                "LabPay n'a pas renvoyé les détails du remboursement."
            )
        if data.get("status") in {"completed", "failed"}:
            refund_id = data.get("id")
            if not isinstance(refund_id, str) or not refund_id:
                raise ProviderPayloadError(
                    "La réponse LabPay ne contient pas d'identifiant de remboursement."
                )
            data = client.get_payment(refund_id)
        refund = apply_refund_data(refund, data)
    except LabPayAPIError as error:
        if isinstance(error.data, dict):
            try:
                refund = apply_refund_data(refund, error.data)
                if refund.status == Refund.Status.FAILED:
                    messages.error(request, refund.failure_message)
                elif refund.status == Refund.Status.SUCCESSFUL:
                    messages.success(request, "Le remboursement a été confirmé.")
                else:
                    messages.info(request, "Le remboursement est en attente.")
            except ProviderPayloadError:
                logger.exception(
                    "Invalid LabPay refund response for %s",
                    refund.reference,
                )
                messages.error(
                    request,
                    "La réponse du prestataire n'a pas pu être vérifiée.",
                )
        elif error.status_code in {401, 403, 404, 409, 422}:
            refund.status = Refund.Status.FAILED
            refund.failure_code = error.code[:80]
            refund.failure_message = str(error)[:255]
            refund.completed_at = timezone.now()
            refund.save()
            messages.error(request, str(error))
        else:
            messages.warning(
                request,
                "Le résultat du remboursement est incertain. Vérifiez son état avant de recommencer.",
            )
    except (LabPayError, ProviderPayloadError) as error:
        logger.warning(
            "Refund remains pending after uncertain LabPay response %s: %s",
            refund.reference,
            error,
        )
        messages.warning(
            request,
            "La demande de remboursement reste en attente de confirmation.",
        )
    else:
        if refund.status == Refund.Status.SUCCESSFUL:
            messages.success(request, "Le remboursement a été confirmé.")
        elif refund.status == Refund.Status.FAILED:
            messages.error(request, refund.failure_message)
        else:
            messages.info(request, "La demande de remboursement est en attente.")

    return redirect("payment_detail", payment_id=payment.pk)


@staff_member_required
@require_POST
def synchronize_refund(request, refund_id):
    refund = get_object_or_404(
        Refund.objects.select_related("payment"),
        pk=refund_id,
    )
    if refund.status != Refund.Status.PENDING:
        messages.info(request, "Ce remboursement a déjà un statut final.")
        return redirect("payment_detail", payment_id=refund.payment_id)

    try:
        client = LabPayClient()
        data = client.sync_payment(refund.provider_refund_id) if (
            refund.provider_refund_id
        ) else client.find_refund_by_reference(refund.reference)
        if data and not refund.provider_refund_id:
            refund_id = data.get("id")
            if isinstance(refund_id, str):
                data = client.sync_payment(refund_id)
        if data is None:
            messages.info(
                request,
                "LabPay ne trouve pas encore ce remboursement. Il reste en attente.",
            )
        else:
            apply_refund_data(refund, data)
            messages.success(
                request,
                "Le statut du remboursement a été vérifié auprès de LabPay.",
            )
    except (LabPayError, ProviderPayloadError) as error:
        logger.warning(
            "Unable to synchronize refund %s: %s",
            refund.reference,
            error,
        )
        messages.error(request, str(error))
    return redirect("payment_detail", payment_id=refund.payment_id)

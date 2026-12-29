from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from payments.models import (
    Payment,
    Refund,
    Subscription,
)


class ProviderPayloadError(Exception):
    pass


def _decimal(value, field):
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as error:
        raise ProviderPayloadError(
            f"Champ LabPay invalide : {field}."
        ) from error


def _verify_payment_payload(payment, data, *, operation):
    confirmed_amount = _decimal(data.get("amount"), "amount")
    expected_amount = _decimal(payment.amount, "stored amount")
    if (
        data.get("reference") != payment.reference
        or data.get("operation") != operation
        or data.get("currency") != payment.currency
        or confirmed_amount != expected_amount
        or data.get("country") != "COD"
        or data.get("provider") != payment.provider_code
        or data.get("livemode") != (payment.mode == Payment.Mode.LIVE)
    ):
        raise ProviderPayloadError(
            "Les détails confirmés par LabPay ne correspondent pas au paiement."
        )


def _apply_payment_data(payment, data):
    _verify_payment_payload(payment, data, operation="deposit")
    provider_status = data.get("status")
    if provider_status not in {"pending", "completed", "failed"}:
        raise ProviderPayloadError("Statut de paiement LabPay inconnu.")

    with transaction.atomic():
        payment = Payment.objects.select_for_update().select_related(
            "subscription"
        ).get(pk=payment.pk)
        if payment.status in {
            Payment.Status.SUCCESSFUL,
            Payment.Status.FAILED,
            Payment.Status.CANCELLED,
            Payment.Status.REFUNDED,
        }:
            if (
                payment.provider_payment_id
                and payment.provider_payment_id != data.get("id")
            ):
                raise ProviderPayloadError(
                    "LabPay a renvoyé un identifiant de paiement inattendu."
                )
            return payment

        provider_id = data.get("id")
        if not isinstance(provider_id, str) or not provider_id:
            raise ProviderPayloadError(
                "La réponse LabPay ne contient pas d'identifiant de paiement."
            )
        if payment.provider_payment_id and payment.provider_payment_id != provider_id:
            raise ProviderPayloadError(
                "LabPay a renvoyé un identifiant de paiement inattendu."
            )

        payment.provider_payment_id = provider_id
        payment.provider_status = provider_status
        payment.provider_transaction_id = (
            data.get("provider_transaction_id") or ""
        )
        payment.fee = _decimal(data.get("fee", "0"), "fee")
        if data.get("total_amount") is not None:
            payment.total_amount = _decimal(
                data["total_amount"],
                "total_amount",
            )

        if provider_status == "completed":
            payment.status = Payment.Status.SUCCESSFUL
            payment.completed_at = timezone.now()
            _activate_subscription(payment.subscription)
        elif provider_status == "failed":
            payment.status = Payment.Status.FAILED
            failure = data.get("failure")
            if isinstance(failure, dict):
                payment.failure_code = str(failure.get("code", ""))[:80]
                payment.failure_message = str(failure.get("message", ""))[:255]
            subscription = payment.subscription
            subscription.status = Subscription.Status.CANCELLED
            subscription.save(update_fields=["status", "updated_at"])

        payment.save()
        return payment


def _activate_subscription(subscription):
    now = timezone.now()
    previous_end = (
        Subscription.objects.select_for_update()
        .filter(
            user=subscription.user,
            offer=subscription.offer,
            status=Subscription.Status.ACTIVE,
            ends_at__gt=now,
        )
        .exclude(pk=subscription.pk)
        .order_by("-ends_at")
        .values_list("ends_at", flat=True)
        .first()
    )
    starts_at = max(now, previous_end) if previous_end else now
    subscription.status = Subscription.Status.ACTIVE
    subscription.starts_at = starts_at
    subscription.ends_at = starts_at + timedelta(
        days=subscription.offer.duration_days
    )
    subscription.save(
        update_fields=["status", "starts_at", "ends_at", "updated_at"]
    )


def apply_payment_data(payment, data):
    return _apply_payment_data(payment, data)


def has_active_premium_access(user):
    now = timezone.now()
    return Subscription.objects.filter(
        user=user,
        status=Subscription.Status.ACTIVE,
        starts_at__lte=now,
        ends_at__gt=now,
    ).exists()


def can_download_premium_pdf(user):
    return (
        not settings.MOBILE_MONEY_PAYMENTS_ENABLED
        or has_active_premium_access(user)
    )


def apply_refund_data(refund, data):
    payment = refund.payment
    if (
        data.get("reference") != refund.reference
        or data.get("operation") != "refund"
        or data.get("currency") != payment.currency
        or _decimal(data.get("amount"), "amount") != refund.amount
        or data.get("country") != "COD"
        or data.get("provider") != payment.provider_code
        or data.get("livemode") != (payment.mode == Payment.Mode.LIVE)
        or data.get("refunded_payment_id") != payment.provider_payment_id
    ):
        raise ProviderPayloadError(
            "Les détails confirmés par LabPay ne correspondent pas au remboursement."
        )

    provider_status = data.get("status")
    if provider_status not in {"pending", "completed", "failed"}:
        raise ProviderPayloadError("Statut de remboursement LabPay inconnu.")

    with transaction.atomic():
        refund = Refund.objects.select_for_update().select_related(
            "payment",
            "payment__subscription",
        ).get(pk=refund.pk)
        if refund.status in {
            Refund.Status.SUCCESSFUL,
            Refund.Status.FAILED,
            Refund.Status.CANCELLED,
        }:
            return refund

        refund_id = data.get("id")
        if not isinstance(refund_id, str) or not refund_id:
            raise ProviderPayloadError(
                "La réponse LabPay ne contient pas d'identifiant de remboursement."
            )
        if (
            refund.provider_refund_id
            and refund.provider_refund_id != refund_id
        ):
            raise ProviderPayloadError(
                "LabPay a renvoyé un identifiant de remboursement inattendu."
            )
        refund.provider_refund_id = refund_id
        refund.provider_status = provider_status

        if provider_status == "completed":
            refund.status = Refund.Status.SUCCESSFUL
            refund.completed_at = timezone.now()
            successful_refunds = list(
                payment.refunds.filter(
                    status=Refund.Status.SUCCESSFUL
                ).values_list("amount", flat=True)
            )
            payment.refunded_amount = (
                sum(successful_refunds, Decimal("0.00")) + refund.amount
            )
            if payment.refunded_amount >= payment.amount:
                payment.status = Payment.Status.REFUNDED
                subscription = payment.subscription
                subscription.status = Subscription.Status.CANCELLED
                subscription.ends_at = timezone.now()
                subscription.save(
                    update_fields=["status", "ends_at", "updated_at"]
                )
            payment.save(
                update_fields=["refunded_amount", "status", "updated_at"]
            )
        elif provider_status == "failed":
            refund.status = Refund.Status.FAILED
            refund.completed_at = timezone.now()
            failure = data.get("failure")
            if isinstance(failure, dict):
                refund.failure_code = str(failure.get("code", ""))[:80]
                refund.failure_message = str(failure.get("message", ""))[:255]

        refund.save()
        return refund

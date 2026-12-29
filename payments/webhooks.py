import hashlib
import hmac
import json
import logging
import time

from django.conf import settings
from django.db import IntegrityError, transaction
from django.http import HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .models import Payment, Refund, WebhookEvent
from .services.subscriptions import (
    ProviderPayloadError,
    apply_payment_data,
    apply_refund_data,
)

logger = logging.getLogger(__name__)
WEBHOOK_TOLERANCE_SECONDS = 300


def verify_signature(raw_body, signature_header, secrets, *, now=None):
    timestamp = None
    signatures = []
    for component in signature_header.split(","):
        key, separator, value = component.strip().partition("=")
        if not separator:
            continue
        if key == "t":
            timestamp = value
        elif key == "v1":
            signatures.append(value)

    if timestamp is None or not signatures:
        return False
    try:
        signed_at = int(timestamp)
    except ValueError:
        return False

    current_time = int(time.time()) if now is None else now
    if abs(current_time - signed_at) > WEBHOOK_TOLERANCE_SECONDS:
        return False

    if any(
        len(signature) != 64
        or any(character not in "0123456789abcdefABCDEF" for character in signature)
        for signature in signatures
    ):
        return False
    try:
        signed_payload = timestamp.encode("ascii") + b"." + raw_body
    except UnicodeEncodeError:
        return False
    for secret in secrets:
        if not secret:
            continue
        expected = hmac.new(
            secret.encode("utf-8"),
            signed_payload,
            hashlib.sha256,
        ).hexdigest()
        if any(hmac.compare_digest(expected, signature) for signature in signatures):
            return True
    return False


@csrf_exempt
@require_POST
def labpay_webhook(request):
    secrets = [
        settings.LABPAY_WEBHOOK_SECRET,
        settings.LABPAY_WEBHOOK_SECRET_PREVIOUS,
    ]
    if not any(secrets):
        logger.error("LabPay webhook received without a configured signing secret.")
        return HttpResponse(status=503)

    signature = request.headers.get("X-Labyrinthe-Signature", "")
    if not verify_signature(request.body, signature, secrets):
        logger.warning("Rejected LabPay webhook with invalid signature.")
        return HttpResponse(status=400)

    try:
        payload = json.loads(request.body)
    except (UnicodeDecodeError, json.JSONDecodeError):
        return HttpResponse(status=400)
    if not isinstance(payload, dict):
        return HttpResponse(status=400)

    event_type = payload.get("event")
    data = payload.get("payment")
    delivery_id = request.headers.get("X-Labyrinthe-Delivery", "")
    event_header = request.headers.get("X-Labyrinthe-Event", "")
    mode_header = request.headers.get("X-Labyrinthe-Mode", "")
    if (
        event_type not in {"payment.completed", "payment.failed"}
        or event_header != event_type
        or not isinstance(data, dict)
        or not delivery_id
        or mode_header not in {"test", "live"}
        or data.get("status")
        != ("completed" if event_type == "payment.completed" else "failed")
    ):
        return HttpResponse(status=400)

    reference = data.get("reference")
    operation = data.get("operation")
    transaction_record = None
    refund_record = None
    try:
        with transaction.atomic():
            if WebhookEvent.objects.filter(delivery_id=delivery_id).exists():
                return HttpResponse(status=200)
            if operation == "deposit" and isinstance(reference, str):
                transaction_record = Payment.objects.select_related(
                    "subscription",
                    "offer",
                ).get(reference=reference)
                if transaction_record.mode != mode_header:
                    raise ProviderPayloadError(
                        "Le mode de la notification ne correspond pas au paiement."
                    )
                apply_payment_data(transaction_record, data)
            elif operation == "refund" and isinstance(reference, str):
                refund_record = Refund.objects.select_related(
                    "payment",
                    "payment__subscription",
                ).get(reference=reference)
                if refund_record.payment.mode != mode_header:
                    raise ProviderPayloadError(
                        "Le mode de la notification ne correspond pas au remboursement."
                    )
                apply_refund_data(refund_record, data)
            else:
                return HttpResponse(status=400)

            WebhookEvent.objects.create(
                delivery_id=delivery_id,
                event_type=event_type,
                payload_sha256=hashlib.sha256(request.body).hexdigest(),
                payment=transaction_record,
                refund=refund_record,
            )
    except (Payment.DoesNotExist, Refund.DoesNotExist):
        logger.warning("Received LabPay webhook for unknown reference %s.", reference)
        return HttpResponse(status=404)
    except ProviderPayloadError as error:
        logger.warning(
            "Rejected inconsistent LabPay webhook for %s: %s",
            reference,
            error,
        )
        return HttpResponse(status=400)
    except IntegrityError:
        if WebhookEvent.objects.filter(delivery_id=delivery_id).exists():
            return HttpResponse(status=200)
        raise
    return HttpResponse(status=200)

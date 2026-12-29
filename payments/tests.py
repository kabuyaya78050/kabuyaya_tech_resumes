import hashlib
import hmac
import json
import time
from decimal import Decimal
from unittest.mock import Mock, patch

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from resumes.models import Resume

from .forms import PaymentInitiationForm
from .models import (
    Payment,
    PremiumOffer,
    Refund,
    Subscription,
    WebhookEvent,
)
from .services.labpay import LabPayClient
from .services.subscriptions import (
    ProviderPayloadError,
    apply_payment_data,
    apply_refund_data,
    has_active_premium_access,
)
from .webhooks import verify_signature


def provider_payment(payment, *, status="completed"):
    amount = Decimal(str(payment.amount))
    return {
        "id": "DEP-TEST-123",
        "reference": payment.reference,
        "operation": "deposit",
        "livemode": False,
        "status": status,
        "amount": format(amount, "f"),
        "fee": "35.00",
        "total_amount": format(amount + Decimal("35.00"), "f"),
        "currency": payment.currency,
        "country": "COD",
        "phone": "0813456789",
        "provider": payment.provider_code,
        "provider_transaction_id": None,
        "failure": None,
        "metadata": {},
        "created_at": "2026-01-01T10:00:00+00:00",
        "completed_at": "2026-01-01T10:01:00+00:00",
        "refunded_amount": "0.00",
    }


class PremiumPaymentTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="premium-user",
            password="test-password",
        )
        self.offer = PremiumOffer.objects.create(
            name="Premium 30 jours",
            slug="premium-test",
            price="1000.00",
            currency=PremiumOffer.Currency.CDF,
            duration_days=30,
        )

    def create_pending_payment(self):
        subscription = Subscription.objects.create(
            user=self.user,
            offer=self.offer,
        )
        return Payment.objects.create(
            user=self.user,
            offer=self.offer,
            subscription=subscription,
            reference="KCV-test-reference",
            provider_code="VODACOM_MPESA_COD",
            provider_name="Vodacom M-Pesa",
            phone_last4="6789",
            amount=self.offer.price,
            currency=self.offer.currency,
            mode=Payment.Mode.TEST,
        )

    def test_only_verified_success_activates_subscription_once(self):
        payment = self.create_pending_payment()

        apply_payment_data(payment, provider_payment(payment))
        subscription = payment.subscription
        subscription.refresh_from_db()
        original_end = subscription.ends_at
        apply_payment_data(payment, provider_payment(payment))

        subscription.refresh_from_db()
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.SUCCESSFUL)
        self.assertEqual(subscription.status, Subscription.Status.ACTIVE)
        self.assertEqual(subscription.ends_at, original_end)
        self.assertTrue(has_active_premium_access(self.user))

    def test_failed_payment_does_not_activate_subscription(self):
        payment = self.create_pending_payment()
        data = provider_payment(payment, status="failed")
        data["failure"] = {"code": "NOT_APPROVED", "message": "Non approuvé"}

        apply_payment_data(payment, data)

        payment.refresh_from_db()
        payment.subscription.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.FAILED)
        self.assertEqual(
            payment.subscription.status,
            Subscription.Status.CANCELLED,
        )
        self.assertFalse(has_active_premium_access(self.user))

    def test_mismatched_provider_amount_cannot_activate_subscription(self):
        payment = self.create_pending_payment()
        data = provider_payment(payment)
        data["amount"] = "999.00"

        with self.assertRaises(ProviderPayloadError):
            apply_payment_data(payment, data)

        self.assertFalse(has_active_premium_access(self.user))

    def test_full_refund_revokes_the_paid_subscription(self):
        payment = self.create_pending_payment()
        apply_payment_data(payment, provider_payment(payment))
        payment.refresh_from_db()
        refund = Refund.objects.create(
            payment=payment,
            reference="KRF-test-reference",
            amount=payment.amount,
        )
        data = {
            "id": "RFD-TEST-123",
            "reference": refund.reference,
            "operation": "refund",
            "livemode": False,
            "status": "completed",
            "amount": format(refund.amount, "f"),
            "fee": "0.00",
            "total_amount": format(refund.amount, "f"),
            "currency": payment.currency,
            "country": "COD",
            "provider": payment.provider_code,
            "refunded_payment_id": payment.provider_payment_id,
        }

        apply_refund_data(refund, data)

        payment.refresh_from_db()
        payment.subscription.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.REFUNDED)
        self.assertEqual(
            payment.subscription.status,
            Subscription.Status.CANCELLED,
        )
        self.assertFalse(has_active_premium_access(self.user))

    def test_dynamic_operator_choices_exclude_closed_providers(self):
        providers = [
            {
                "provider": "AIRTEL_COD",
                "name": "Airtel Money",
                "currencies": {"CDF": {"status": "OPERATIONAL"}},
            },
            {
                "provider": "ORANGE_COD",
                "name": "Orange Money",
                "currencies": {"CDF": {"status": "CLOSED"}},
            },
            {
                "provider": "VODACOM_MPESA_COD",
                "name": "Vodacom M-Pesa",
                "currencies": {"CDF": {"status": "OPERATIONAL"}},
            },
        ]

        form = PaymentInitiationForm(providers=providers, currency="CDF")

        self.assertEqual(
            form.fields["operator"].choices,
            [
                ("AIRTEL_COD", "Airtel Money"),
                ("VODACOM_MPESA_COD", "Vodacom M-Pesa"),
            ],
        )
        self.assertNotIn("pin", form.fields)

    @override_settings(
        LABPAY_API_KEY="test_example",
        LABPAY_MODE="test",
        LABPAY_BASE_URL="https://api.labyrinthe-rdc.com/api",
    )
    @patch("payments.services.labpay.urlopen")
    def test_labpay_deposit_uses_documented_endpoint_and_payload(self, mock_urlopen):
        response = Mock()
        response.status = 201
        response.read.return_value = b'{"data":{"status":"pending"}}'
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        mock_urlopen.return_value = response
        client = LabPayClient()

        client.create_deposit(
            amount="1000.00",
            currency="CDF",
            phone="0813456789",
            provider="VODACOM_MPESA_COD",
            reference="KCV-example-reference",
            callback_url="https://example.org/payments/webhooks/labpay/",
            customer_message="KABUYAYA Premium",
            metadata={"payment_id": "5"},
        )

        request = mock_urlopen.call_args.args[0]
        self.assertEqual(
            request.full_url,
            "https://api.labyrinthe-rdc.com/api/V2/deposits",
        )
        self.assertEqual(
            request.get_header("Authorization"),
            "Bearer test_example",
        )
        body = json.loads(request.data)
        self.assertEqual(body["provider"], "VODACOM_MPESA_COD")
        self.assertEqual(body["country"], "COD")
        self.assertNotIn("pin", body)

    def test_webhook_signature_supports_secret_rotation_and_rejects_replay(self):
        timestamp = str(int(time.time()))
        body = b'{"event":"payment.completed"}'
        secret = "whsec-current"
        signature = hmac.new(
            secret.encode(),
            timestamp.encode() + b"." + body,
            hashlib.sha256,
        ).hexdigest()
        header = f"t={timestamp},v1={signature}"

        self.assertTrue(
            verify_signature(
                body,
                header,
                ["whsec-previous", secret],
            )
        )
        self.assertFalse(
            verify_signature(
                body,
                header,
                [secret],
                now=int(timestamp) + 301,
            )
        )

    @override_settings(
        LABPAY_WEBHOOK_SECRET="whsec-test",
        LABPAY_WEBHOOK_SECRET_PREVIOUS="",
    )
    def test_signed_webhook_is_idempotent_and_activates_once(self):
        payment = self.create_pending_payment()
        data = provider_payment(payment)
        payload = json.dumps(
            {"event": "payment.completed", "payment": data},
            separators=(",", ":"),
        ).encode()
        timestamp = str(int(time.time()))
        signature = hmac.new(
            b"whsec-test",
            timestamp.encode() + b"." + payload,
            hashlib.sha256,
        ).hexdigest()
        headers = {
            "HTTP_X_LABYRINTHE_SIGNATURE": f"t={timestamp},v1={signature}",
            "HTTP_X_LABYRINTHE_DELIVERY": "delivery-test-1",
            "HTTP_X_LABYRINTHE_EVENT": "payment.completed",
            "HTTP_X_LABYRINTHE_MODE": "test",
        }

        first = self.client.post(
            reverse("labpay_webhook"),
            data=payload,
            content_type="application/json",
            **headers,
        )
        second = self.client.post(
            reverse("labpay_webhook"),
            data=payload,
            content_type="application/json",
            **headers,
        )

        payment.refresh_from_db()
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(payment.status, Payment.Status.SUCCESSFUL)
        self.assertEqual(WebhookEvent.objects.count(), 1)

    @override_settings(
        LABPAY_WEBHOOK_SECRET="whsec-test",
        LABPAY_WEBHOOK_SECRET_PREVIOUS="",
    )
    def test_invalid_webhook_signature_cannot_activate_subscription(self):
        payment = self.create_pending_payment()
        payload = json.dumps(
            {
                "event": "payment.completed",
                "payment": provider_payment(payment),
            }
        )

        response = self.client.post(
            reverse("labpay_webhook"),
            data=payload,
            content_type="application/json",
            HTTP_X_LABYRINTHE_SIGNATURE="t=1,v1=invalid",
            HTTP_X_LABYRINTHE_DELIVERY="invalid-delivery",
            HTTP_X_LABYRINTHE_EVENT="payment.completed",
            HTTP_X_LABYRINTHE_MODE="test",
        )

        payment.refresh_from_db()
        self.assertEqual(response.status_code, 400)
        self.assertEqual(payment.status, Payment.Status.PENDING)
        self.assertFalse(has_active_premium_access(self.user))

    @override_settings(
        LABPAY_API_KEY="test_example",
        LABPAY_MODE="test",
        LABPAY_CALLBACK_BASE_URL="https://example.org",
        LABPAY_WEBHOOK_SECRET="whsec-test",
        MOBILE_MONEY_PAYMENTS_ENABLED=True,
    )
    @patch("payments.views.LabPayClient.list_providers")
    @patch("payments.views.LabPayClient.create_deposit")
    def test_pending_deposit_does_not_unlock_premium_or_store_full_phone(
        self,
        create_deposit,
        list_providers,
    ):
        resume = Resume.objects.create(
            user=self.user,
            title="Mon CV",
            full_name="Camille Exemple",
            email="camille@example.com",
            phone="0812345678",
        )
        provider = {
            "provider": "VODACOM_MPESA_COD",
            "name": "Vodacom M-Pesa",
            "name_displayed_to_customer": "Vodacom M-Pesa",
            "currencies": {"CDF": {"status": "OPERATIONAL"}},
        }
        list_providers.return_value = [provider]
        create_deposit.side_effect = lambda **kwargs: {
            "data": {
                "id": "DEP-PENDING-1",
                "reference": kwargs["reference"],
                "operation": "deposit",
                "livemode": False,
                "status": "pending",
                "amount": kwargs["amount"],
                "fee": "35.00",
                "total_amount": "1035.00",
                "currency": kwargs["currency"],
                "country": "COD",
                "provider": kwargs["provider"],
                "provider_transaction_id": None,
            }
        }
        self.client.force_login(self.user)

        response = self.client.post(
            reverse("payment_initiate", args=[self.offer.pk]),
            {"operator": "VODACOM_MPESA_COD", "phone": "081 345 6789"},
        )
        duplicate_response = self.client.post(
            reverse("payment_initiate", args=[self.offer.pk]),
            {"operator": "VODACOM_MPESA_COD", "phone": "081 345 6789"},
        )

        payment = Payment.objects.get(user=self.user, offer=self.offer)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(duplicate_response.status_code, 302)
        self.assertEqual(payment.status, Payment.Status.PENDING)
        self.assertEqual(payment.phone_last4, "6789")
        self.assertFalse(hasattr(payment, "phone"))
        self.assertFalse(has_active_premium_access(self.user))
        create_deposit.assert_called_once()

    @override_settings(MOBILE_MONEY_PAYMENTS_ENABLED=True)
    def test_offer_list_is_available_without_authentication(self):
        response = self.client.get(reverse("payment_offers"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.offer.name)

    @override_settings(MOBILE_MONEY_PAYMENTS_ENABLED=False)
    @patch("payments.views.LabPayClient")
    def test_mobile_money_payment_is_suspended_for_page_and_direct_requests(
        self,
        labpay_client,
    ):
        self.client.force_login(self.user)

        offers_response = self.client.get(reverse("payment_offers"))
        self.assertEqual(offers_response.status_code, 200)
        self.assertContains(
            offers_response,
            "Les nouvelles souscriptions Premium sont temporairement indisponibles.",
        )
        self.assertNotContains(offers_response, "Mobile Money")
        self.assertNotContains(offers_response, "Choisir cette offre")
        self.assertNotContains(offers_response, "1000.00")

        for method in (self.client.get, self.client.post):
            response = method(
                reverse("payment_initiate", args=[self.offer.pk])
            )
            self.assertRedirects(response, reverse("payment_offers"))

        self.assertFalse(Payment.objects.exists())
        self.assertFalse(Subscription.objects.exists())
        labpay_client.assert_not_called()

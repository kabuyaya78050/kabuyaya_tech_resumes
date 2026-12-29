from decimal import Decimal
import uuid

from django.contrib.auth.models import User
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone


class PremiumOffer(models.Model):
    class Currency(models.TextChoices):
        CDF = "CDF", "Franc congolais (CDF)"
        USD = "USD", "Dollar américain (USD)"

    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=80, unique=True)
    description = models.TextField(blank=True)
    price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.01"))],
        help_text="Laissez vide pour masquer l'achat jusqu'à la configuration du prix.",
    )
    currency = models.CharField(
        max_length=3,
        choices=Currency.choices,
        default=Currency.CDF,
    )
    duration_days = models.PositiveSmallIntegerField(
        default=30,
        validators=[MinValueValidator(1)],
    )
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("sort_order", "price", "name")
        verbose_name = "Offre Premium"
        verbose_name_plural = "Offres Premium"

    def __str__(self):
        return self.name


class Subscription(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "En attente de paiement"
        ACTIVE = "active", "Active"
        EXPIRED = "expired", "Expirée"
        CANCELLED = "cancelled", "Annulée"

    user = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="subscriptions",
    )
    offer = models.ForeignKey(
        PremiumOffer,
        on_delete=models.PROTECT,
        related_name="subscriptions",
    )
    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.PENDING,
    )
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "Abonnement"
        verbose_name_plural = "Abonnements"

    def __str__(self):
        return f"{self.user} — {self.offer}"

    @property
    def effective_status(self):
        if (
            self.status == self.Status.ACTIVE
            and self.ends_at
            and self.ends_at <= timezone.now()
        ):
            return self.Status.EXPIRED
        return self.status


class Payment(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "En attente"
        SUCCESSFUL = "successful", "Réussi"
        FAILED = "failed", "Échoué"
        CANCELLED = "cancelled", "Annulé"
        REFUNDED = "refunded", "Remboursé"

    class Mode(models.TextChoices):
        TEST = "test", "Test"
        LIVE = "live", "Production"

    user = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="payments",
    )
    offer = models.ForeignKey(
        PremiumOffer,
        on_delete=models.PROTECT,
        related_name="payments",
    )
    subscription = models.OneToOneField(
        Subscription,
        on_delete=models.PROTECT,
        related_name="payment",
    )
    reference = models.CharField(max_length=40, unique=True, editable=False)
    provider_payment_id = models.CharField(
        max_length=100,
        unique=True,
        null=True,
        blank=True,
    )
    provider_transaction_id = models.CharField(max_length=150, blank=True)
    provider_code = models.CharField(max_length=60)
    provider_name = models.CharField(max_length=100)
    phone_last4 = models.CharField(max_length=4)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3)
    fee = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    total_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
    )
    refunded_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    mode = models.CharField(max_length=4, choices=Mode.choices)
    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.PENDING,
    )
    provider_status = models.CharField(max_length=40, blank=True)
    failure_code = models.CharField(max_length=80, blank=True)
    failure_message = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)
        constraints = [
            models.UniqueConstraint(
                fields=("user", "offer"),
                condition=Q(status="pending"),
                name="one_pending_payment_per_user_offer",
            ),
        ]
        verbose_name = "Paiement"
        verbose_name_plural = "Paiements"

    def __str__(self):
        return f"{self.reference} — {self.get_status_display()}"


class Refund(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "En attente"
        SUCCESSFUL = "successful", "Réussi"
        FAILED = "failed", "Échoué"
        CANCELLED = "cancelled", "Annulé"

    payment = models.ForeignKey(
        Payment,
        on_delete=models.PROTECT,
        related_name="refunds",
    )
    reference = models.CharField(max_length=40, unique=True, editable=False)
    provider_refund_id = models.CharField(
        max_length=100,
        unique=True,
        null=True,
        blank=True,
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.PENDING,
    )
    provider_status = models.CharField(max_length=40, blank=True)
    failure_code = models.CharField(max_length=80, blank=True)
    failure_message = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)
        constraints = [
            models.UniqueConstraint(
                fields=("payment",),
                condition=Q(status="pending"),
                name="one_pending_refund_per_payment",
            ),
        ]
        verbose_name = "Remboursement"
        verbose_name_plural = "Remboursements"

    def __str__(self):
        return f"{self.reference} — {self.get_status_display()}"


class WebhookEvent(models.Model):
    delivery_id = models.CharField(max_length=150, unique=True)
    event_type = models.CharField(max_length=80)
    payload_sha256 = models.CharField(max_length=64)
    payment = models.ForeignKey(
        Payment,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="webhook_events",
    )
    refund = models.ForeignKey(
        Refund,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="webhook_events",
    )
    received_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-received_at",)
        verbose_name = "Notification de paiement"
        verbose_name_plural = "Notifications de paiement"

    def __str__(self):
        return f"{self.event_type} — {self.delivery_id}"

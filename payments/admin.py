from django.contrib import admin
from django.urls import reverse
from django.utils.html import format_html

from .models import (
    Payment,
    PremiumOffer,
    Refund,
    Subscription,
    WebhookEvent,
)


@admin.register(PremiumOffer)
class PremiumOfferAdmin(admin.ModelAdmin):
    list_display = ("name", "price", "currency", "duration_days", "is_active")
    list_filter = ("is_active", "currency")
    prepopulated_fields = {"slug": ("name",)}
    search_fields = ("name", "slug")


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ("user", "offer", "status", "starts_at", "ends_at")
    list_filter = ("status", "offer")
    search_fields = ("user__username", "user__email", "offer__name")
    readonly_fields = (
        "user",
        "offer",
        "status",
        "starts_at",
        "ends_at",
        "created_at",
        "updated_at",
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = (
        "reference",
        "user",
        "offer",
        "provider_name",
        "amount",
        "currency",
        "mode",
        "status",
        "created_at",
        "payment_link",
    )
    list_filter = ("status", "mode", "provider_code", "currency", "created_at")
    search_fields = (
        "reference",
        "provider_payment_id",
        "user__username",
        "user__email",
    )
    readonly_fields = tuple(
        field.name
        for field in Payment._meta.fields
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(description="Suivi")
    def payment_link(self, obj):
        return format_html(
            '<a href="{}">Ouvrir</a>',
            reverse("payment_detail", args=[obj.pk]),
        )


@admin.register(Refund)
class RefundAdmin(admin.ModelAdmin):
    list_display = (
        "reference",
        "payment",
        "amount",
        "status",
        "provider_refund_id",
        "created_at",
    )
    list_filter = ("status", "created_at")
    search_fields = ("reference", "provider_refund_id", "payment__reference")
    readonly_fields = tuple(field.name for field in Refund._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(WebhookEvent)
class WebhookEventAdmin(admin.ModelAdmin):
    list_display = (
        "delivery_id",
        "event_type",
        "payment",
        "refund",
        "received_at",
    )
    list_filter = ("event_type", "received_at")
    search_fields = ("delivery_id", "payment__reference", "refund__reference")
    readonly_fields = tuple(
        field.name
        for field in WebhookEvent._meta.fields
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return True

    def has_delete_permission(self, request, obj=None):
        return False

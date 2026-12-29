from django.urls import path

from . import views
from .webhooks import labpay_webhook


urlpatterns = [
    path("", views.offer_list, name="payment_offers"),
    path(
        "offers/<int:offer_id>/pay/",
        views.initiate_payment,
        name="payment_initiate",
    ),
    path(
        "transactions/",
        views.payment_history,
        name="payment_history",
    ),
    path(
        "subscriptions/",
        views.subscription_list,
        name="subscription_list",
    ),
    path(
        "transactions/<int:payment_id>/",
        views.payment_detail,
        name="payment_detail",
    ),
    path(
        "transactions/<int:payment_id>/sync/",
        views.synchronize_payment,
        name="payment_sync",
    ),
    path(
        "transactions/<int:payment_id>/refund/",
        views.request_refund,
        name="payment_refund",
    ),
    path(
        "refunds/<int:refund_id>/sync/",
        views.synchronize_refund,
        name="refund_sync",
    ),
    path("webhooks/labpay/", labpay_webhook, name="labpay_webhook"),
]

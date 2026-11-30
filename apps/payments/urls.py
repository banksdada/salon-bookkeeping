from django.urls import path

from .views import (
    PaymentMethodCreateView,
    PaymentMethodListView,
    PaymentMethodUpdateView,
    SubscriptionAdminView,
)
from .webhooks import handle_webhook

app_name = "payments"

urlpatterns = [
    path('methods/', PaymentMethodListView.as_view(), name='method-list'),
    path('methods/add/', PaymentMethodCreateView.as_view(), name='method-create'),
    path('methods/<int:pk>/edit/', PaymentMethodUpdateView.as_view(), name='method-update'),
    path('admin/subscriptions/', SubscriptionAdminView.as_view(), name='admin-subscriptions'),
    path('webhook/', handle_webhook, name='webhook'),
    path('webhook', handle_webhook, name='webhook-no-slash'),
]

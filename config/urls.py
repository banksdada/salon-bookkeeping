from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("apps.salon.urls", namespace="salon-api")),
    path("api/payments/", include("apps.payments.urls", namespace="payments-api")),
]

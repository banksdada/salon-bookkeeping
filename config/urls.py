from django.contrib import admin
from django.urls import path, include
from apps.core.views import health_check
from apps.frontend.views import SignupView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health_check, name="health_check"),
    path("api/", include("apps.salon.urls")),
    path("api/payments/", include("apps.payments.urls")),
    path("", include("apps.reporting.urls")),
    path("", include("apps.frontend.urls")),
    path("auth/signup/", SignupView.as_view(), name="signup"),
    path("accounts/", include("django.contrib.auth.urls")),
]

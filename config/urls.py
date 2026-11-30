from django.contrib import admin
from django.urls import path, include
from django.views.generic import RedirectView
from apps.core.views import health_check
from apps.frontend.views import SignupView
from apps.frontend.email_confirmation import SignupCheckEmailView, confirm_email

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health_check, name="health_check"),
    path("api/", include("apps.salon.urls")),
    path("api/payments/", include("apps.payments.urls")),
    path("", include("apps.reporting.urls")),
    path("", include("apps.frontend.urls")),
    path("auth/signup/", SignupView.as_view(), name="signup"),
    path("auth/signup/check-email/", SignupCheckEmailView.as_view(), name="signup_check_email"),
    path("auth/confirm/<uidb64>/<token>/", confirm_email, name="confirm_email"),
    path("accounts/", include("django.contrib.auth.urls")),
    path("", RedirectView.as_view(pattern_name="frontend:dashboard", permanent=False), name="root"),
]

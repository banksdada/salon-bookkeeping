"""Maintenance-mode middleware (global_test.md #8).

Mode comes from settings.MAINTENANCE_MODE (env MAINTENANCE_MODE):
- off:      everything passes
- readonly: reads pass; writes from non-staff get a 503
- down:     everyone except staff gets the friendly 503 page

Staff users (is_staff, i.e. admins) always pass, so the site can be
managed while closed. The health endpoint always passes (uptime checks).
"""
from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import render

SAFE_METHODS = ("GET", "HEAD", "OPTIONS")


class MaintenanceMode:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        mode = (getattr(settings, "MAINTENANCE_MODE", "off") or "off").lower()

        if mode in ("off", "readonly") and mode == "off":
            return self.get_response(request)

        if request.path == "/api/health/":
            return self.get_response(request)

        user = getattr(request, "user", None)
        if user is not None and getattr(user, "is_authenticated", False) and user.is_staff:
            return self.get_response(request)

        if mode == "down":
            return self._blocked(request, "We're briefly closed for maintenance.")

        if mode == "readonly" and request.method not in SAFE_METHODS:
            return self._blocked(request, "The site is read-only during maintenance.")

        return self.get_response(request)

    def _blocked(self, request, detail):
        if request.path.startswith("/api/"):
            return JsonResponse(
                {"error": "maintenance", "detail": detail}, status=503
            )
        response = render(request, "503.html", {"detail": detail}, status=503)
        return response

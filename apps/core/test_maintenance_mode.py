"""Tests for the env-driven maintenance mode (global_test.md #8)."""
from types import SimpleNamespace

from django.http import HttpResponse
from django.test import RequestFactory, SimpleTestCase, override_settings

from apps.core.middleware import MaintenanceMode


def _ok(request):
    return HttpResponse("ok")


class MaintenanceModeTests(SimpleTestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.middleware = MaintenanceMode(_ok)

    def _request(self, method="get", path="/", user=None):
        request = getattr(self.factory, method)(path)
        request.user = user or SimpleNamespace(is_authenticated=False, is_staff=False)
        return request

    @override_settings(MAINTENANCE_MODE="down")
    def test_down_blocks_anonymous_visitors(self):
        response = self.middleware(self._request())
        self.assertEqual(response.status_code, 503)

    @override_settings(MAINTENANCE_MODE="down")
    def test_down_still_lets_staff_through(self):
        staff = SimpleNamespace(is_authenticated=True, is_staff=True)
        response = self.middleware(self._request(user=staff))
        self.assertEqual(response.status_code, 200)

    @override_settings(MAINTENANCE_MODE="down")
    def test_health_endpoint_always_passes(self):
        response = self.middleware(self._request(path="/api/health/"))
        self.assertEqual(response.status_code, 200)

    @override_settings(MAINTENANCE_MODE="readonly")
    def test_readonly_allows_reads_blocks_writes(self):
        self.assertEqual(self.middleware(self._request("get")).status_code, 200)
        self.assertEqual(self.middleware(self._request("post")).status_code, 503)

    @override_settings(MAINTENANCE_MODE="off")
    def test_off_passes_everything(self):
        self.assertEqual(self.middleware(self._request("post")).status_code, 200)

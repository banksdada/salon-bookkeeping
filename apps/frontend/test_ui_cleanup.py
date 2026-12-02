from pathlib import Path

from django.conf import settings
from django.test import TestCase
from django.urls import reverse

from apps.payments.test_access import make_account


class NavigationLookTests(TestCase):
    def setUp(self):
        _, self.user = make_account()
        self.client.force_login(self.user)

    def test_navigation_uses_the_light_bar_not_the_pink_one(self):
        response = self.client.get(reverse('frontend:dashboard'))
        self.assertNotContains(response, 'navbar-dark')
        self.assertContains(response, 'navbar-light')

    def test_current_page_is_marked_in_the_navigation(self):
        response = self.client.get(reverse('frontend:dashboard'))
        self.assertContains(response, 'aria-current="page"')

    def test_stylesheet_gives_phone_buttons_a_44px_tap_target(self):
        css = Path(settings.BASE_DIR, 'static', 'css', 'app.css').read_text()
        self.assertIn('min-height: 44px', css)


class FormLookTests(TestCase):
    def setUp(self):
        self.css = Path(settings.BASE_DIR, 'static', 'css', 'app.css').read_text()

    def test_forms_sit_in_one_card(self):
        self.assertIn('.form-narrow form', self.css)

    def test_inputs_are_large_enough_to_stop_phone_zoom(self):
        self.assertIn('font-size: 16px', self.css)

from django.contrib.auth.models import User
from django.test import TestCase


class AdminBrandTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser('brandadmin', 'brand@example.com', 'pw-12345!')
        self.client.force_login(self.admin)

    def test_admin_forces_light_brand_palette(self):
        response = self.client.get('/admin/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '--body-fg: #1A1417')
        self.assertContains(response, '--body-bg: #F8F5F1')

    def test_admin_replaces_default_add_and_change_icons(self):
        response = self.client.get('/admin/')
        self.assertContains(response, '.addlink, .changelink')
        self.assertContains(response, 'background-image: none')


class AdminHomeFriendlyTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser('friendlyadmin', 'friendly@example.com', 'pw-12345!', first_name='Product')
        self.client.force_login(self.admin)

    def test_home_welcomes_the_admin_by_first_name(self):
        response = self.client.get('/admin/')
        self.assertContains(response, 'Welcome back, Product.')

    def test_home_shows_the_welcome_photo_and_logo(self):
        response = self.client.get('/admin/')
        self.assertContains(response, 'img/login-welcome.jpg')
        self.assertContains(response, 'img/logo.jpg')

    def test_home_hides_the_technical_site_administration_heading(self):
        response = self.client.get('/admin/')
        self.assertContains(response, '.dashboard #content h1 { display: none')

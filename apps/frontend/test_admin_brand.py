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

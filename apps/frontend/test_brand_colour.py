from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase


class BrandColourTests(SimpleTestCase):
    def test_bootstrap_primary_and_links_use_the_brand_accent(self):
        css = (Path(settings.BASE_DIR) / 'static' / 'css' / 'app.css').read_text()
        self.assertIn('--bs-primary: #C4325B;', css)
        self.assertIn('--bs-link-color: #C4325B;', css)
        self.assertIn('--bs-focus-ring-color', css)

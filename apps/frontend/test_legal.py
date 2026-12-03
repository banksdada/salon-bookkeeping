from unittest.mock import MagicMock, patch
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.core.models import Profile
from apps.frontend import signup_protection
from apps.frontend.legal import TERMS_VERSION
from django.contrib.auth.models import User


def signup_data(**overrides):
    data = {
        'salon_name': 'Test Salon',
        'email': 'owner@example.com',
        'password': 'longpassword1',
        'password_confirm': 'longpassword1',
        'website': '',
        'form_token': signup_protection.make_token(),
    }
    data.update(overrides)
    return data


@override_settings(SIGNUP_MIN_SECONDS=0)
class SignupTermsTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_signup_without_accepting_terms_is_refused(self):
        response = self.client.post(reverse('signup'), signup_data())
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(email='owner@example.com').exists())

    @patch('apps.payments.utils.create_subscription_with_trial', new=MagicMock(return_value=MagicMock(id='sub_terms')))
    @patch('apps.payments.utils.create_stripe_customer', return_value='cus_terms')
    def test_signup_records_terms_version_and_time(self, _c):
        self.client.post(reverse('signup'), signup_data(accept_terms='on'))
        profile = Profile.objects.get(user__email='owner@example.com')
        self.assertEqual(profile.terms_version, TERMS_VERSION)
        self.assertIsNotNone(profile.terms_accepted_at)

    def test_signup_page_links_to_terms_and_privacy(self):
        response = self.client.get(reverse('signup'))
        self.assertContains(response, reverse('frontend:terms'))
        self.assertContains(response, reverse('frontend:privacy'))


class LegalPagesTests(TestCase):
    def test_legal_pages_have_no_placeholders_and_name_the_company(self):
        for name in ('privacy', 'terms'):
            response = self.client.get(reverse('frontend:' + name))
            self.assertNotContains(response, '[')
            self.assertContains(response, 'Webawesome Consult UK Ltd')
            self.assertContains(response, '10699878')
            self.assertContains(response, 'WN3 5NQ')

    def test_privacy_page_is_public_and_covers_new_features(self):
        response = self.client.get(reverse('frontend:privacy'))
        self.assertEqual(response.status_code, 200)
        for heading in ('Stripe', 'Your rights'):
            self.assertContains(response, heading)
        for removed in ('Voice assistant', 'Client names', 'Speech-to-text and AI providers',
                        'Assistant activity log', 'AI provider'):
            self.assertNotContains(response, removed)

    def test_terms_page_is_public_and_covers_key_terms(self):
        response = self.client.get(reverse('frontend:terms'))
        self.assertEqual(response.status_code, 200)
        for heading in ('Your account', 'Free trial', 'Not tax advice',
                        'Ending your account', 'Governing law'):
            self.assertContains(response, heading)
        self.assertNotContains(response, 'Assistant drafts')


class LegalLinksTests(TestCase):
    def test_footer_links_to_terms_and_privacy_on_public_pages(self):
        response = self.client.get(reverse('login'))
        self.assertContains(response, reverse('frontend:terms'))
        self.assertContains(response, reverse('frontend:privacy'))

    def test_contact_addresses_are_the_published_mailboxes(self):
        response = self.client.get(reverse('frontend:privacy'))
        self.assertContains(response, 'banks@beautybookedup.co.uk')


class WordmarkTests(TestCase):
    def test_wordmark_is_on_public_pages(self):
        response = self.client.get(reverse('login'))
        self.assertContains(response, '<tspan class="wm-beauty">BEAUTY</tspan>')
        self.assertContains(response, 'textLength="1000"')


class AdminPreviewTests(TestCase):
    def test_admin_login_has_description_and_logo_preview(self):
        response = self.client.get('/admin/login/')
        self.assertContains(response, 'name="description"')
        self.assertContains(response, 'og:image" content="http://testserver/static/img/og-image.png')


class BeautyCategoriesTests(TestCase):
    def test_default_categories_cover_beauty_business_costs(self):
        from apps.salon.utils import DEFAULT_HMRC_CATEGORIES
        for name in ('Chair & Room Rent', 'Retail Stock', 'Card & Booking Fees',
                     'Marketing & Advertising', 'Memberships & Publications', 'Training'):
            self.assertIn(name, DEFAULT_HMRC_CATEGORIES)
        self.assertNotIn('Client Entertainment', DEFAULT_HMRC_CATEGORIES)

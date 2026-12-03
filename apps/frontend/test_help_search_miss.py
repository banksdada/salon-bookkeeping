from datetime import timedelta
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.core.models import HelpSearchMiss
from apps.payments.test_access import make_account


class HelpSearchMissTests(TestCase):
    def setUp(self):
        _, self.user = make_account()
        self.url = reverse('frontend:help-search-miss')

    def test_anonymous_post_is_refused_and_nothing_is_stored(self):
        response = self.client.post(self.url, {'q': 'invoice'})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(HelpSearchMiss.objects.count(), 0)

    def test_logged_in_miss_stores_only_the_words(self):
        self.client.force_login(self.user)
        response = self.client.post(self.url, {'q': 'VAT returns'})
        self.assertEqual(response.status_code, 204)
        miss = HelpSearchMiss.objects.get()
        self.assertEqual(miss.query, 'VAT returns')

    def test_stored_row_has_no_link_to_the_account(self):
        field_names = {field.name for field in HelpSearchMiss._meta.get_fields()}
        self.assertEqual(field_names, {'id', 'query', 'created_at'})

    def test_empty_search_is_not_stored(self):
        self.client.force_login(self.user)
        response = self.client.post(self.url, {'q': '   '})
        self.assertEqual(response.status_code, 204)
        self.assertEqual(HelpSearchMiss.objects.count(), 0)

    def test_long_search_is_cut_to_100_characters(self):
        self.client.force_login(self.user)
        self.client.post(self.url, {'q': 'x' * 250})
        self.assertEqual(len(HelpSearchMiss.objects.get().query), 100)

    def test_get_is_not_allowed(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(self.url).status_code, 405)

    def test_old_misses_are_deleted_when_a_new_one_is_saved(self):
        old = HelpSearchMiss.objects.create(query='old search')
        HelpSearchMiss.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=31))
        self.client.force_login(self.user)
        self.client.post(self.url, {'q': 'new search'})
        self.assertFalse(HelpSearchMiss.objects.filter(query='old search').exists())
        self.assertTrue(HelpSearchMiss.objects.filter(query='new search').exists())

    def test_cleanup_command_deletes_only_misses_older_than_30_days(self):
        old = HelpSearchMiss.objects.create(query='old search')
        HelpSearchMiss.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=31))
        HelpSearchMiss.objects.create(query='recent search')
        call_command('purge_help_search_misses', stdout=StringIO())
        self.assertEqual(list(HelpSearchMiss.objects.values_list('query', flat=True)), ['recent search'])

    def test_help_page_says_what_is_kept_and_for_how_long(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse('frontend:help'))
        self.assertContains(response, 'deleted after 30 days')
        self.assertContains(response, 'no link to your account')
        self.assertContains(response, 'data-url="%s"' % self.url)

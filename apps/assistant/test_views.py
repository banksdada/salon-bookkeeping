from datetime import date
from unittest import mock

from django.test import TestCase, override_settings
from django.urls import reverse

from apps.assistant.models import AssistantEvent
from apps.payments.test_access import make_account
from apps.salon.models import Client, HMRCCategory


class AssistantPageTests(TestCase):
    def setUp(self):
        self.tenant, self.user = make_account()
        self.client.force_login(self.user)
        HMRCCategory.objects.create(tenant=self.tenant, name='Treatments')
        Client.objects.create(tenant=self.tenant, name='Mia Patel')

    def test_page_shows_sentence_box(self):
        response = self.client.get(reverse('frontend:assistant'))
        self.assertContains(response, 'name="sentence"')
        self.assertContains(response, 'Type what happened')

    def test_anonymous_user_is_sent_to_login(self):
        self.client.logout()
        response = self.client.get(reverse('frontend:assistant'))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login/', response['Location'])

    def test_sentence_returns_draft_in_form_that_saves_via_transaction_create(self):
        response = self.client.post(reverse('frontend:assistant'), {
            'sentence': 'Took £60 for Treatments from Mia Patel',
        })
        self.assertContains(response, 'value="60.00"')
        self.assertContains(response, 'action="%s"' % reverse('frontend:transaction_create'))
        self.assertContains(response, 'Check this before saving')

    def test_incomplete_sentence_asks_a_question_instead_of_a_draft(self):
        response = self.client.post(reverse('frontend:assistant'), {
            'sentence': 'Took cash for Treatments',
        })
        self.assertContains(response, 'How much was it?')
        self.assertNotContains(response, 'Check this before saving')

    def test_event_is_logged_without_storing_the_sentence(self):
        self.client.post(reverse('frontend:assistant'), {
            'sentence': 'Took £60 for Treatments from Mia Patel',
        })
        event = AssistantEvent.objects.get()
        self.assertEqual(event.outcome, AssistantEvent.Outcome.DRAFT)
        self.assertEqual(event.tenant, self.tenant)
        field_names = [f.name for f in AssistantEvent._meta.get_fields()]
        self.assertFalse(any('sentence' in name or 'text' in name for name in field_names))

    def test_activity_log_shows_only_this_salons_events(self):
        _, other_user = make_account()
        AssistantEvent.objects.create(
            tenant=other_user.profile.tenant, user=other_user, outcome=AssistantEvent.Outcome.QUESTION)
        AssistantEvent.objects.create(
            tenant=self.tenant, user=self.user, outcome=AssistantEvent.Outcome.QUESTION)
        response = self.client.get(reverse('frontend:assistant'))
        self.assertEqual(len(response.context['events']), 1)

    @override_settings(ASSISTANT_PROVIDER='opencode', ASSISTANT_DPA_SIGNED=False)
    def test_live_provider_without_signed_dpa_is_not_used(self):
        response = self.client.post(reverse('frontend:assistant'), {
            'sentence': 'Took £60 for Treatments',
        })
        self.assertContains(response, 'The assistant is not available right now.')
        self.assertFalse(AssistantEvent.objects.exists())


class ProviderSelectionTests(TestCase):
    @override_settings(ASSISTANT_PROVIDER='standin')
    def test_standin_needs_no_agreement(self):
        from apps.assistant.providers import get_model, StandInModel
        self.assertIsInstance(get_model(), StandInModel)

    @override_settings(ASSISTANT_PROVIDER='opencode', ASSISTANT_DPA_SIGNED=True)
    def test_unbuilt_live_provider_refuses_rather_than_falling_back(self):
        from django.core.exceptions import ImproperlyConfigured
        from apps.assistant.providers import get_model
        with self.assertRaises(ImproperlyConfigured):
            get_model()

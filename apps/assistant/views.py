from django.core.exceptions import ImproperlyConfigured
from django.urls import reverse
from django.utils import timezone
from django.views.generic import FormView
from django.contrib.auth.mixins import LoginRequiredMixin

from apps.assistant.forms import SentenceForm
from apps.assistant.models import AssistantEvent
from apps.assistant.providers import get_model
from apps.assistant.service import handle_sentence
from apps.frontend.forms import ExpenseForm, TransactionForm
from apps.payments.access import WriteRequiresAccessMixin
from apps.salon.expense_categories import EXPENSE_CATEGORIES, OTHER
from apps.salon.models import Client, HMRCCategory

# Draft types that save as a Transaction. 'expense' saves as an Expense.
TRANSACTION_TYPES = {'income', 'deposit', 'refund'}


class AssistantView(LoginRequiredMixin, WriteRequiresAccessMixin, FormView):
    """Type one sentence, see a draft, then save it through the normal form. Nothing saves here."""

    form_class = SentenceForm
    template_name = 'authenticated/assistant/index.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        tenant = self.request.user.profile.tenant
        context['events'] = AssistantEvent.objects.filter(tenant=tenant)[:10]
        return context

    def form_valid(self, form):
        user = self.request.user
        tenant = user.profile.tenant
        categories = list(HMRCCategory.objects.filter(tenant=tenant)
                          .order_by('name').values_list('name', flat=True))
        client_names = list(Client.objects.filter(tenant=tenant).values_list('name', flat=True))
        try:
            model = get_model()
        except ImproperlyConfigured:
            return self.render_to_response(self.get_context_data(form=form, unavailable=True))

        result = handle_sentence(form.cleaned_data['sentence'], client_names, categories,
                                 timezone.now().date(), model)
        context = self.get_context_data(form=SentenceForm())
        if not result.ok:
            AssistantEvent.objects.create(tenant=tenant, user=user, outcome=AssistantEvent.Outcome.QUESTION)
            context['question'] = result.question
            return self.render_to_response(context)

        draft = result.draft
        if draft['type'] in TRANSACTION_TYPES:
            context['draft_form'] = TransactionForm(
                initial={'amount': draft['amount'], 'transaction_type': draft['type'].upper(),
                         'category': draft['category'], 'date': draft['date'],
                         'description': draft['description']},
                tenant=tenant)
            context['save_url'] = reverse('frontend:transaction_create')
        elif draft['type'] == 'expense':
            # Salon category names may not be on the fixed expense list: keep the name in the note.
            known = draft['category'] in EXPENSE_CATEGORIES
            context['draft_form'] = ExpenseForm(
                initial={'amount': draft['amount'],
                         'category': draft['category'] if known else OTHER,
                         'category_note': '' if known else draft['category'],
                         'date': draft['date'], 'description': draft['description']},
                tenant=tenant)
            context['save_url'] = reverse('frontend:expense_create')
        else:
            AssistantEvent.objects.create(tenant=tenant, user=user, outcome=AssistantEvent.Outcome.QUESTION)
            context['question'] = 'Payments are not saved by the assistant yet. Please add this one on the transaction form.'
            return self.render_to_response(context)

        AssistantEvent.objects.create(tenant=tenant, user=user, outcome=AssistantEvent.Outcome.DRAFT)
        return self.render_to_response(context)

import hmac

from django import forms
from django.conf import settings
from django.contrib.auth.models import User
from django.utils.html import format_html, format_html_join
from django.utils.safestring import mark_safe
from django.urls import reverse
from apps.reporting.tax import TAX_TYPES, tax_year_choices, tax_year_for
from apps.salon.models import Transaction, Expense, HMRCCategory
from apps.frontend import signup_protection
from apps.salon.expense_categories import DRAWINGS_CATEGORY, EXPENSE_CATEGORIES, EXPENSE_CATEGORY_CHOICES, OTHER
from apps.salon.models import TransactionType


class SignupForm(forms.Form):
    salon_name = forms.CharField(max_length=255, label='Business name')
    email = forms.EmailField()
    password = forms.CharField(
        widget=forms.PasswordInput, min_length=8,
        help_text='At least 8 characters.',
    )
    password_confirm = forms.CharField(widget=forms.PasswordInput)
    invite_code = forms.CharField(
        label='Invite code',
        help_text='Beauty Booked Up is invite-only during beta.',
    )
    accept_terms = forms.BooleanField(
        required=True,
        error_messages={'required': 'Please agree to the Terms and Privacy Policy to sign up.'},
    )
    # Honeypot: hidden with CSS in the template so bots fill it.
    website = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={
            'tabindex': '-1', 'autocomplete': 'off', 'aria-hidden': 'true',
        }),
    )
    # Signed render time; a callable initial gives every rendered form a fresh token.
    form_token = forms.CharField(
        required=False, widget=forms.HiddenInput, initial=signup_protection.make_token,
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['accept_terms'].label = mark_safe(
            'I have read and agree to the '
            f'<a href="{reverse("frontend:terms")}" target="_blank">Terms</a> and the '
            f'<a href="{reverse("frontend:privacy")}" target="_blank">Privacy Policy</a>.'
        )
        if not getattr(settings, 'SIGNUP_INVITE_REQUIRED', False):
            del self.fields['invite_code']

    def clean_invite_code(self):
        code = self.cleaned_data['invite_code'].strip()
        valid_codes = getattr(settings, 'SIGNUP_INVITE_CODES', [])
        if not any(hmac.compare_digest(code.encode(), valid.encode()) for valid in valid_codes):
            raise forms.ValidationError('That invite code is not valid.')
        return code

    def clean_email(self):
        email = self.cleaned_data['email']
        if User.objects.filter(username=email).exists():
            raise forms.ValidationError('An account with this email already exists.')
        from apps.core.mail_guard import domain_deliverable

        if not domain_deliverable(email):
            raise forms.ValidationError('That email domain does not appear to accept email.')
        return email

    def clean(self):
        cleaned_data = super().clean()
        if signup_protection.honeypot_triggered(cleaned_data.get(signup_protection.HONEYPOT_FIELD)):
            raise forms.ValidationError(signup_protection.REJECTED_MESSAGE)
        if not signup_protection.token_is_acceptable(cleaned_data.get(signup_protection.TOKEN_FIELD)):
            raise forms.ValidationError(signup_protection.REJECTED_MESSAGE)
        if cleaned_data.get('password') != cleaned_data.get('password_confirm'):
            self.add_error('password_confirm', 'Passwords do not match.')
        return cleaned_data


CATEGORY_DATALIST_ID = 'category-suggestions'


class CategoryInput(forms.TextInput):
    """Text input that suggests choices via a datalist but accepts any text."""

    def __init__(self, attrs=None, suggestions=()):
        super().__init__(attrs)
        self.suggestions = list(suggestions)

    def render(self, name, value, attrs=None, renderer=None):
        attrs = {**(attrs or {}), 'list': CATEGORY_DATALIST_ID}
        input_html = super().render(name, value, attrs, renderer)
        options = format_html_join('', '<option value="{}">', ((s,) for s in self.suggestions))
        return format_html('{}<datalist id="{}">{}</datalist>', input_html, CATEGORY_DATALIST_ID, options)


class CategorySuggestionMixin:
    """Suggest the salon's own HMRC category names; any free text is still valid."""

    def __init__(self, *args, tenant=None, **kwargs):
        super().__init__(*args, **kwargs)
        names = []
        if tenant is not None:
            names = list(HMRCCategory.objects.filter(tenant=tenant)
                         .order_by('name').values_list('name', flat=True))
        self.fields['category'].widget = CategoryInput(
            attrs={'class': 'form-control'}, suggestions=names)


class TransactionForm(CategorySuggestionMixin, forms.ModelForm):
    expense_category = forms.ChoiceField(
        label='Expense category', required=False,
        choices=[('', 'Choose a category')] + EXPENSE_CATEGORY_CHOICES,
        widget=forms.Select(attrs={'class': 'form-select'}),
    )

    def __init__(self, *args, **kwargs):
        kwargs.setdefault('label_suffix', '')
        super().__init__(*args, **kwargs)
        # Tap buttons, not a dropdown: no blank placeholder, nothing pre-selected.
        field = self.fields['transaction_type']
        field.choices = [choice for choice in field.choices if choice[0]]
        field.initial = None
        # Requirements depend on the type, so clean() checks them.
        self.fields['category'].required = False
        self.fields['category_note'].required = False
        self.fields['category_note'].label = 'Please describe this expense'
        self.fields['tax_year'] = forms.ChoiceField(
            label='Tax year', required=False,
            choices=[('', 'Worked out from the date')] + tax_year_choices(),
            widget=forms.Select(attrs={'class': 'form-select'}),
            help_text='Tax years run from 6 April to 5 April.',
        )
        self.order_fields(['amount', 'transaction_type', 'expense_category', 'category_note',
                           'tax_year', 'category', 'date', 'description'])

    class Meta:
        model = Transaction
        fields = ['amount', 'transaction_type', 'category', 'category_note', 'tax_year', 'date', 'description']
        help_texts = {
            'amount': 'In pounds, for example 25.00.',
            'transaction_type': 'Choose a type. Income is money in. Deposits and refunds are kept separate from income.',
            'category': 'For example: Treatments, Products or Rent.',
            'description': 'Optional. A short note helps when you look back later.',
        }
        widgets = {
            'amount': forms.NumberInput(attrs={'step': '0.01', 'class': 'form-control'}),
            'transaction_type': forms.RadioSelect(attrs={'class': 'type-choice'}),
            'category': forms.TextInput(attrs={'class': 'form-control'}),
            'category_note': forms.TextInput(attrs={'class': 'form-control'}),
            'date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'description': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
        }

    def clean(self):
        cleaned = super().clean()
        kind = cleaned.get('transaction_type')
        if kind == TransactionType.EXPENSE:
            choice = cleaned.get('expense_category') or ''
            if choice not in EXPENSE_CATEGORIES:
                self.add_error('expense_category', 'Choose an expense category.')
            note = (cleaned.get('category_note') or '').strip()
            if choice == OTHER and not note:
                self.add_error('category_note', 'Please describe this expense.')
            cleaned['category'] = choice
            cleaned['category_note'] = note if choice == OTHER else ''
        elif kind == TransactionType.DRAWINGS:
            cleaned['category'] = DRAWINGS_CATEGORY
            cleaned['category_note'] = ''
            cleaned['tax_year'] = ''
        elif kind in TAX_TYPES:
            # Tax entries are not income or expenses: no category, just a tax year.
            if cleaned.get('date') and not cleaned.get('tax_year'):
                cleaned['tax_year'] = tax_year_for(cleaned['date'])
            cleaned['category'] = ''
            cleaned['category_note'] = ''
        else:
            cleaned['tax_year'] = ''
            if not (cleaned.get('category') or '').strip():
                self.add_error('category', 'Please give a category.')
            cleaned['category_note'] = ''
        return cleaned


class ExpenseForm(forms.ModelForm):
    category = forms.ChoiceField(
        label='Category',
        choices=[('', 'Choose a category')] + EXPENSE_CATEGORY_CHOICES,
        widget=forms.Select(attrs={'class': 'form-select'}),
        help_text='Choose the closest match. Pick Other and describe it if none fit.',
    )

    def __init__(self, *args, tenant=None, **kwargs):
        kwargs.setdefault('label_suffix', '')
        super().__init__(*args, **kwargs)
        self.fields['category_note'].required = False
        self.fields['category_note'].label = 'Please describe this expense'
        self.order_fields(['amount', 'category', 'category_note', 'date', 'description', 'receipt'])

    class Meta:
        model = Expense
        fields = ['amount', 'category', 'category_note', 'date', 'description', 'receipt']
        help_texts = {
            'amount': 'In pounds, for example 25.00.',
            'description': 'Optional. A short note helps when you look back later.',
            'receipt': 'Optional. A photo or PDF of the receipt, up to 5 MB.',
        }
        widgets = {
            'amount': forms.NumberInput(attrs={'step': '0.01', 'class': 'form-control'}),
            'category_note': forms.TextInput(attrs={'class': 'form-control'}),
            'date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'description': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
        }

    def clean(self):
        cleaned = super().clean()
        choice = cleaned.get('category') or ''
        note = (cleaned.get('category_note') or '').strip()
        if choice == OTHER and not note:
            self.add_error('category_note', 'Please describe this expense.')
        cleaned['category_note'] = note if choice == OTHER else ''
        return cleaned


class AccountDeleteForm(forms.Form):
    confirm = forms.CharField(
        label='Type DELETE to confirm',
        help_text='This closes your account and stops billing. You cannot undo it.',
    )

    def clean_confirm(self):
        if self.cleaned_data['confirm'].strip() != 'DELETE':
            raise forms.ValidationError('Please type DELETE exactly, in capitals.')
        return 'DELETE'

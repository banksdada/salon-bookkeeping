import hmac

from django import forms
from django.conf import settings
from django.contrib.auth.models import User
from apps.salon.models import Transaction, Expense
from apps.frontend import signup_protection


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


class TransactionForm(forms.ModelForm):
    class Meta:
        model = Transaction
        fields = ['amount', 'transaction_type', 'category', 'date', 'description']
        help_texts = {
            'amount': 'In pounds, for example 25.00.',
            'transaction_type': 'Income is money in. Deposits and refunds are kept separate from income.',
            'category': 'For example: Treatments, Products or Rent.',
            'description': 'Optional. A short note helps when you look back later.',
        }
        widgets = {
            'amount': forms.NumberInput(attrs={'step': '0.01', 'class': 'form-control'}),
            'transaction_type': forms.Select(attrs={'class': 'form-select'}),
            'category': forms.TextInput(attrs={'class': 'form-control'}),
            'date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'description': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
        }


class ExpenseForm(forms.ModelForm):
    class Meta:
        model = Expense
        fields = ['amount', 'category', 'date', 'description']
        help_texts = {
            'amount': 'In pounds, for example 25.00.',
            'category': 'For example: Stock, Rent or Travel.',
            'description': 'Optional. A short note helps when you look back later.',
        }
        widgets = {
            'amount': forms.NumberInput(attrs={'step': '0.01', 'class': 'form-control'}),
            'category': forms.TextInput(attrs={'class': 'form-control'}),
            'date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'description': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
        }

from decimal import Decimal

from django import forms

from apps.salon.models import ClientInvoice, ClientInvoiceLine


class ClientInvoiceForm(forms.ModelForm):
    class Meta:
        model = ClientInvoice
        fields = ['client_name', 'client_email', 'issue_date', 'due_date']
        labels = {
            'client_name': "Client's name",
            'client_email': "Client's email (optional)",
            'issue_date': 'Date issued',
            'due_date': 'Payment due by (optional)',
        }
        help_texts = {
            'client_email': 'Shown on the invoice so the client knows where it was sent.',
            'due_date': 'Leave blank if you have not agreed a due date.',
        }
        error_messages = {
            'client_name': {'required': "Please enter the client's name."},
            'issue_date': {'required': 'Please choose the date the invoice was issued.'},
        }
        widgets = {
            'issue_date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'due_date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'client_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Amara Johnson'}),
            'client_email': forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'e.g. amara@example.com'}),
        }


class ClientInvoiceLineForm(forms.ModelForm):
    class Meta:
        model = ClientInvoiceLine
        fields = ['description', 'amount']
        labels = {'description': "What it's for", 'amount': 'Amount (£)'}
        error_messages = {
            'description': {'required': 'Please describe what this line is for.'},
            'amount': {'required': 'Please enter an amount for this line.',
                       'invalid': 'Please enter the amount as a number, such as 45 or 45.50.'},
        }
        widgets = {
            'description': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Hair colour'}),
            'amount': forms.NumberInput(attrs={'step': '0.01', 'class': 'form-control', 'placeholder': '0.00',
                                               'inputmode': 'decimal'}),
        }

    def clean_amount(self):
        amount = self.cleaned_data['amount']
        if amount <= Decimal('0'):
            raise forms.ValidationError('The amount must be more than £0.')
        return amount


ClientInvoiceLineFormSet = forms.inlineformset_factory(
    ClientInvoice, ClientInvoiceLine, form=ClientInvoiceLineForm, extra=3, can_delete=False,
    min_num=1, validate_min=True)
ClientInvoiceLineFormSet.validation_error_messages = {
    'too_few_forms': 'Please add at least one line to the invoice.',
}

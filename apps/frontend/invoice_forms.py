from decimal import Decimal

from django import forms

from apps.salon.models import ClientInvoice, ClientInvoiceLine


class ClientInvoiceForm(forms.ModelForm):
    class Meta:
        model = ClientInvoice
        fields = ['client_name', 'client_email', 'issue_date', 'due_date']
        widgets = {
            'issue_date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'due_date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'client_name': forms.TextInput(attrs={'class': 'form-control'}),
            'client_email': forms.EmailInput(attrs={'class': 'form-control'}),
        }


class ClientInvoiceLineForm(forms.ModelForm):
    class Meta:
        model = ClientInvoiceLine
        fields = ['description', 'amount']
        widgets = {
            'description': forms.TextInput(attrs={'class': 'form-control'}),
            'amount': forms.NumberInput(attrs={'step': '0.01', 'class': 'form-control'}),
        }

    def clean_amount(self):
        amount = self.cleaned_data['amount']
        if amount <= Decimal('0'):
            raise forms.ValidationError('The amount must be more than £0.')
        return amount


ClientInvoiceLineFormSet = forms.inlineformset_factory(
    ClientInvoice, ClientInvoiceLine, form=ClientInvoiceLineForm, extra=3, can_delete=False, min_num=1, validate_min=True)

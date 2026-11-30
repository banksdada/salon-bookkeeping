from decimal import Decimal

from django import forms

from apps.reporting.tax import tax_year_choices, tax_year_for


class TaxPotForm(forms.Form):
    """The 'Add to tax pot' form. Saves the same records as the Add Transaction tax types."""

    KIND_CHOICES = [('SET_ASIDE', 'Set aside'), ('PAID', 'Paid to HMRC')]

    date = forms.DateField(widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}))
    amount = forms.DecimalField(
        label='Amount (£)', max_digits=10, decimal_places=2, min_value=Decimal('0.01'),
        widget=forms.NumberInput(attrs={'step': '0.01', 'class': 'form-control'}),
        error_messages={'min_value': 'The amount must be more than £0.'},
    )
    kind = forms.ChoiceField(choices=KIND_CHOICES, initial='SET_ASIDE',
                             widget=forms.RadioSelect)
    tax_year = forms.ChoiceField(required=False, widget=forms.Select(attrs={'class': 'form-select'}))
    note = forms.CharField(required=False, max_length=255,
                           widget=forms.TextInput(attrs={'class': 'form-control'}))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['tax_year'].choices = [('', 'Worked out from the date')] + tax_year_choices()

    def clean(self):
        cleaned = super().clean()
        if cleaned.get('date') and not cleaned.get('tax_year'):
            cleaned['tax_year'] = tax_year_for(cleaned['date'])
        return cleaned

    def transaction_type(self):
        return 'TAX_SET_ASIDE' if self.cleaned_data['kind'] == 'SET_ASIDE' else 'TAX_PAID_HMRC'

    def apply_to(self, txn):
        data = self.cleaned_data
        txn.transaction_type = self.transaction_type()
        txn.date = data['date']
        txn.amount = data['amount']
        txn.tax_year = data['tax_year']
        txn.description = data['note']
        txn.category = ''
        txn.category_note = ''
        return txn

    @classmethod
    def initial_for(cls, txn):
        return {
            'date': txn.date,
            'amount': txn.amount,
            'kind': 'PAID' if txn.transaction_type == 'TAX_PAID_HMRC' else 'SET_ASIDE',
            'tax_year': txn.tax_year,
            'note': txn.description,
        }

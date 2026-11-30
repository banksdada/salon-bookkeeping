from datetime import date
from decimal import Decimal

from django import forms

from apps.salon.expense_categories import EXPENSE_CATEGORY_CHOICES
from apps.salon.models import Bill


class BillForm(forms.ModelForm):
    category = forms.ChoiceField(choices=EXPENSE_CATEGORY_CHOICES, label='Category')

    class Meta:
        model = Bill
        fields = ['supplier', 'description', 'category', 'amount', 'bill_date', 'due_date']
        widgets = {
            'bill_date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'due_date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'supplier': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.TextInput(attrs={'class': 'form-control'}),
            'amount': forms.NumberInput(attrs={'step': '0.01', 'class': 'form-control'}),
        }

    def clean_amount(self):
        amount = self.cleaned_data['amount']
        if amount <= Decimal('0'):
            raise forms.ValidationError('The amount must be more than £0.')
        return amount


class BillPayForm(forms.Form):
    paid_date = forms.DateField(initial=date.today,
                                widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}))

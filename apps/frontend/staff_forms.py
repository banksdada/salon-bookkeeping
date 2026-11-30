from decimal import Decimal

from django import forms

from apps.salon.models import Staff, StaffCostPart


class StaffForm(forms.ModelForm):
    class Meta:
        model = Staff
        fields = ['name', 'role', 'employment_type', 'is_active']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'role': forms.TextInput(attrs={'class': 'form-control'}),
            'employment_type': forms.Select(attrs={'class': 'form-select'}),
        }
        labels = {'is_active': 'Active (uncheck to stop paying this person)'}


class StaffPaydayForm(forms.Form):
    """Records what the salon pays for one payday. Take-home pay is not recorded."""

    staff = forms.ModelChoiceField(queryset=Staff.objects.none(), label='Who was paid',
                                   widget=forms.Select(attrs={'class': 'form-select'}))
    date = forms.DateField(widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}))
    gross_pay = forms.DecimalField(label='Gross pay (£)', max_digits=10, decimal_places=2,
                                   min_value=Decimal('0'), required=False, initial=Decimal('0'),
                                   help_text='Pay before tax and National Insurance is taken off.',
                                   widget=forms.NumberInput(attrs={'step': '0.01', 'class': 'form-control'}))
    employer_ni = forms.DecimalField(label='Employer National Insurance (£)', max_digits=10,
                                     decimal_places=2, min_value=Decimal('0'), required=False,
                                     initial=Decimal('0'),
                                     widget=forms.NumberInput(attrs={'step': '0.01', 'class': 'form-control'}))
    pension = forms.DecimalField(label='Employer pension (£)', max_digits=10, decimal_places=2,
                                 min_value=Decimal('0'), required=False, initial=Decimal('0'),
                                 widget=forms.NumberInput(attrs={'step': '0.01', 'class': 'form-control'}))
    description = forms.CharField(required=False, max_length=255,
                                  widget=forms.TextInput(attrs={'class': 'form-control'}))

    def __init__(self, *args, tenant, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['staff'].queryset = Staff.objects.filter(tenant=tenant, is_active=True)

    def clean(self):
        cleaned = super().clean()
        amounts = {
            StaffCostPart.WAGES: cleaned.get('gross_pay') or Decimal('0'),
            StaffCostPart.EMPLOYER_NI: cleaned.get('employer_ni') or Decimal('0'),
            StaffCostPart.PENSION: cleaned.get('pension') or Decimal('0'),
        }
        if not any(amount > 0 for amount in amounts.values()):
            raise forms.ValidationError('Enter at least one amount for this payday.')
        cleaned['amounts'] = {part: amount for part, amount in amounts.items() if amount > 0}
        return cleaned

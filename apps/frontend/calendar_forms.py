from decimal import Decimal

from django import forms


class CalendarSettingsForm(forms.Form):
    name = forms.CharField(max_length=100, label='Name for this calendar',
                           widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. My booking app'}))
    feed_url = forms.URLField(label='Calendar feed link (starts with https://)',
                              help_text='Copy this from your booking tool or calendar. It is stored encrypted.',
                              widget=forms.URLInput(attrs={'class': 'form-control'}))

    def clean_feed_url(self):
        url = self.cleaned_data['feed_url']
        if not url.startswith('https://'):
            raise forms.ValidationError('The calendar link must start with https://.')
        return url


class RecordAppointmentForm(forms.Form):
    amount = forms.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal('0.01'),
                                label='Amount you charged (£)',
                                error_messages={'required': 'Please enter the amount you charged.',
                                                'min_value': 'The amount must be more than £0.'},
                                widget=forms.NumberInput(attrs={'step': '0.01', 'class': 'form-control'}))
    date = forms.DateField(label='Date paid',
                           widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}))

from django import forms
from django.db.models import Q

from apps.salon.models import Service, ServiceGroup


class ServiceForm(forms.ModelForm):
    class Meta:
        model = Service
        fields = ['name', 'group', 'price', 'deposit', 'duration_minutes', 'colour', 'active']
        labels = {'duration_minutes': 'Duration in minutes (optional)', 'deposit': 'Deposit (optional)'}
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'price': forms.NumberInput(attrs={'step': '0.01', 'class': 'form-control'}),
            'deposit': forms.NumberInput(attrs={'step': '0.01', 'class': 'form-control'}),
            'duration_minutes': forms.NumberInput(attrs={'class': 'form-control'}),
            'colour': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '#C4325B'}),
        }

    def __init__(self, *args, tenant, **kwargs):
        super().__init__(*args, **kwargs)
        visible = Q(is_hidden=False)
        if self.instance.pk and self.instance.group_id:
            visible |= Q(pk=self.instance.group_id)
        self.fields['group'].queryset = ServiceGroup.objects.filter(tenant=tenant).filter(visible)
        self.fields['group'].required = True
        self.fields['group'].empty_label = 'Choose a group'
        for name in ('deposit', 'duration_minutes', 'colour'):
            self.fields[name].required = False

    def clean_price(self):
        price = self.cleaned_data['price']
        if price < 0:
            raise forms.ValidationError('The price cannot be negative.')
        return price

    def clean_deposit(self):
        deposit = self.cleaned_data.get('deposit')
        if deposit is not None and deposit < 0:
            raise forms.ValidationError('The deposit cannot be negative.')
        return deposit


class ServiceGroupForm(forms.ModelForm):
    class Meta:
        model = ServiceGroup
        fields = ['name', 'is_hidden']
        widgets = {'name': forms.TextInput(attrs={'class': 'form-control'})}

    def __init__(self, *args, tenant, **kwargs):
        super().__init__(*args, **kwargs)
        self.tenant = tenant

    def clean_name(self):
        name = self.cleaned_data['name'].strip()
        clash = ServiceGroup.objects.filter(tenant=self.tenant, name__iexact=name)
        if self.instance.pk:
            clash = clash.exclude(pk=self.instance.pk)
        if clash.exists():
            raise forms.ValidationError('You already have a group with this name.')
        return name

from django import forms

from apps.salon.models import BusinessProfile


class BusinessProfileForm(forms.ModelForm):
    class Meta:
        model = BusinessProfile
        fields = ['business_name', 'address', 'phone', 'email', 'invoice_prefix', 'bank_details']
        labels = {
            'business_name': 'Business name (as shown on invoices)',
            'invoice_prefix': 'Invoice number prefix',
            'bank_details': 'How clients should pay (optional)',
        }
        help_texts = {
            'invoice_prefix': 'Invoices are numbered like INV-0001. Change INV to your own short code.',
        }
        widgets = {
            'address': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
            'bank_details': forms.Textarea(attrs={'rows': 3, 'class': 'form-control',
                                                  'placeholder': 'e.g. Bank: Example Bank, Sort code: 12-34-56, Account: 12345678'}),
        }

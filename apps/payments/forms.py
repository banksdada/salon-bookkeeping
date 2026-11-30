from django import forms

from .models import PaymentMethod


class PaymentMethodForm(forms.ModelForm):
    """Form for adding or editing a card captured with a Stripe SetupIntent."""

    class Meta:
        model = PaymentMethod
        fields = ['is_default']
        widgets = {
            'is_default': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    def __init__(self, *args, **kwargs):
        self.stripe_payment_method_id = kwargs.pop('stripe_payment_method_id', None)
        self.card_last_four = kwargs.pop('card_last_four', None)
        self.card_brand = kwargs.pop('card_brand', None)
        self.card_error = kwargs.pop('card_error', None)
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned_data = super().clean()
        if self.card_error:
            self.add_error(None, self.card_error)
            return cleaned_data
        if self.instance and self.instance.pk:
            return cleaned_data

        if not self.stripe_payment_method_id:
            self.add_error(None, 'A confirmed Stripe payment method is required.')
        if not (self.card_last_four and self.card_last_four.isdigit()
                and len(self.card_last_four) == 4):
            self.add_error(None, 'Enter valid card details (last four digits).')
        if not self.card_brand:
            self.add_error(None, 'Card brand is required.')
        return cleaned_data

    def save(self, commit=True):
        instance = super().save(commit=False)
        if self.stripe_payment_method_id:
            instance.stripe_payment_method_id = self.stripe_payment_method_id
        if self.card_last_four:
            instance.card_last_four = self.card_last_four
        if self.card_brand:
            instance.card_brand = self.card_brand
        if commit:
            instance.save()
        return instance

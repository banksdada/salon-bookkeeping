from django import forms
from .models import PaymentMethod


class PaymentMethodForm(forms.ModelForm):
    """Form for adding/updating payment methods using Stripe SetupIntent."""

    class Meta:
        model = PaymentMethod
        fields = ['is_default']

    def __init__(self, *args, **kwargs):
        self.stripe_payment_method_id = kwargs.pop('stripe_payment_method_id', None)
        self.card_last_four = kwargs.pop('card_last_four', None)
        self.card_brand = kwargs.pop('card_brand', None)
        super().__init__(*args, **kwargs)

    def save(self, commit=True):
        instance = super().save(commit=False)
        # Populate Stripe-related fields from SetupIntent result
        instance.stripe_payment_method_id = self.stripe_payment_method_id
        instance.card_last_four = self.card_last_four
        instance.card_brand = self.card_brand
        if commit:
            instance.save()
        return instance

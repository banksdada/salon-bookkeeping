from django import forms


class SentenceForm(forms.Form):
    sentence = forms.CharField(
        max_length=300,
        label='Type what happened',
        help_text='One sentence, for example: Took £60 cash for Treatments from Mia.',
        widget=forms.TextInput(attrs={'class': 'form-control', 'autocomplete': 'off'}),
    )

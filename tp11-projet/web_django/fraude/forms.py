from django import forms

class TransactionForm(forms.Form):
    montant = forms.FloatField(label="Montant (MAD)", min_value=0.01, max_value=1_000_000)
    anciennete = forms.IntegerField(label="Ancienneté du compte (mois)", min_value=0, max_value=600)
    freq_24h = forms.IntegerField(label="Opérations sur 24 h", min_value=0, max_value=500)
    nuit = forms.BooleanField(label="Opération de nuit", required=False)

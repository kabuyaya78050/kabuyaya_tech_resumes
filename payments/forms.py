import re
from decimal import Decimal

from django import forms
from django.core.exceptions import ValidationError


class PaymentInitiationForm(forms.Form):
    operator = forms.ChoiceField(label="Opérateur Mobile Money")
    phone = forms.CharField(
        label="Numéro Mobile Money",
        max_length=20,
        help_text="Ne saisissez jamais votre code PIN.",
    )

    def __init__(self, *args, providers=(), currency="CDF", **kwargs):
        super().__init__(*args, **kwargs)
        options = []
        for provider in providers:
            code = provider.get("provider")
            name = (
                provider.get("name_displayed_to_customer")
                or provider.get("name")
            )
            currencies = provider.get("currencies")
            currency_rules = (
                currencies.get(currency)
                if isinstance(currencies, dict)
                else None
            )
            if (
                not isinstance(code, str)
                or not isinstance(name, str)
                or not isinstance(currency_rules, dict)
                or currency_rules.get("status") == "CLOSED"
            ):
                continue
            options.append((code, name))
        self.fields["operator"].choices = options

    def clean_phone(self):
        phone = self.cleaned_data["phone"].strip()
        normalized = re.sub(r"[\s()-]", "", phone)
        if normalized.startswith("00"):
            normalized = normalized[2:]
        if normalized.startswith("+"):
            normalized = normalized[1:]
        if not normalized.isdigit() or not 8 <= len(normalized) <= 15:
            raise ValidationError(
                "Saisissez un numéro Mobile Money valide."
            )
        return normalized


class RefundForm(forms.Form):
    amount = forms.DecimalField(
        label="Montant à rembourser",
        min_value=Decimal("0.01"),
        max_digits=12,
        decimal_places=2,
    )

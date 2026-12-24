from rest_framework import serializers

from .models import Currency, ExchangeRate


class MoneySerializer(serializers.Serializer):
    """Montant dans la monnaie demandée (CDF par défaut, USD sur demande)."""

    amount = serializers.DecimalField(max_digits=16, decimal_places=2)
    currency = serializers.ChoiceField(choices=Currency.choices)


class ExchangeRateSerializer(serializers.ModelSerializer):
    class Meta:
        model = ExchangeRate
        fields = ["cdf_per_usd", "effective_from"]

from decimal import ROUND_HALF_UP, Decimal

from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import APIException, ValidationError

from .models import Currency, ExchangeRate

CENT = Decimal("0.01")


class ExchangeRateUnavailable(APIException):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_detail = "Le taux de change USD n'est pas encore configuré."
    default_code = "exchange_rate_unavailable"


def current_rate(at=None):
    rate = (
        ExchangeRate.objects.filter(effective_from__lte=at or timezone.now())
        .order_by("-effective_from")
        .first()
    )
    if rate is None:
        raise ExchangeRateUnavailable()
    return rate


def parse_currency(value, default=Currency.CDF):
    """Lit un code monnaie fourni par le client (« usd », « CDF »…)."""
    if value in (None, ""):
        return default
    code = str(value).upper()
    if code not in Currency.values:
        raise ValidationError({"currency": f"Monnaie inconnue : choisir parmi {', '.join(Currency.values)}."})
    return code


def convert_from_cdf(amount_cdf, currency, rate=None):
    """Convertit un montant en CDF vers la monnaie demandée, arrondi au centime."""
    amount_cdf = Decimal(amount_cdf)
    if currency == Currency.CDF:
        return amount_cdf.quantize(CENT, ROUND_HALF_UP)
    rate = rate or current_rate()
    return (amount_cdf / rate.cdf_per_usd).quantize(CENT, ROUND_HALF_UP)


class PriceContext:
    """Monnaie d'affichage d'une requête + taux utilisé (chargé une seule fois)."""

    def __init__(self, currency=Currency.CDF):
        self.currency = currency
        self.rate = current_rate() if currency != Currency.CDF else None

    def money(self, amount_cdf):
        if amount_cdf is None:
            return None
        return {
            "amount": str(convert_from_cdf(amount_cdf, self.currency, self.rate)),
            "currency": self.currency,
        }

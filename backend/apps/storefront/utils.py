from apps.catalog.pricing import PriceCalculator
from apps.currency.models import Currency
from apps.currency.services import ExchangeRateUnavailable, PriceContext

SESSION_CURRENCY = "currency"


def get_currency(request):
    currency = request.session.get(SESSION_CURRENCY, Currency.CDF)
    return currency if currency in Currency.values else Currency.CDF


def price_context(request):
    """Monnaie d'affichage du visiteur ; repli en CDF si le taux USD manque."""
    try:
        return PriceContext(get_currency(request))
    except ExchangeRateUnavailable:
        request.session[SESSION_CURRENCY] = Currency.CDF
        return PriceContext(Currency.CDF)


def serializer_context(request, **extra):
    """Contexte identique à celui de l'API : mêmes prix, mêmes règles."""
    return {"request": request, "prices": price_context(request), "calculator": PriceCalculator(), **extra}

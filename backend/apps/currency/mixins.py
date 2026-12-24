from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter

from .services import PriceContext, parse_currency

CURRENCY_PARAMETER = OpenApiParameter(
    "currency", OpenApiTypes.STR, enum=["CDF", "USD"],
    description="Monnaie d'affichage des prix (CDF par défaut).",
)


class CurrencyMixin:
    """Ajoute `prices` (PriceContext) au contexte des serializers, selon ?currency=."""

    def get_price_context(self):
        if not hasattr(self, "_price_context"):
            currency = parse_currency(self.request.query_params.get("currency"))
            self._price_context = PriceContext(currency)
        return self._price_context

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["prices"] = self.get_price_context()
        return context

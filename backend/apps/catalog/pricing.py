from collections import defaultdict
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from django.utils import timezone


@dataclass(frozen=True)
class Price:
    original: Decimal  # prix normal (CDF)
    final: Decimal  # prix réellement payé (CDF), après promotion éventuelle
    percent_off: Decimal | None = None

    @property
    def is_discounted(self):
        return self.final < self.original


class PriceCalculator:
    """Calcule le prix de vente d'une variante. Point unique utilisé par le
    catalogue, le panier et les commandes : les règles restent identiques partout."""

    def __init__(self, at=None):
        self.at = at or timezone.now()
        self._by_product = None
        self._by_category = None

    def _load_promotions(self):
        """Charge une seule fois les promotions actives (2 requêtes au total)."""
        from apps.promotions.models import CatalogPromotion

        from .models import Category

        self._by_product, self._by_category = defaultdict(Decimal), defaultdict(Decimal)
        promotions = CatalogPromotion.objects.active(self.at).prefetch_related("products", "categories")
        if not promotions:
            return
        children = defaultdict(list)
        for pk, parent_id in Category.objects.values_list("pk", "parent_id"):
            children[parent_id].append(pk)
        for promo in promotions:
            for product in promo.products.all():
                self._by_product[product.pk] = max(self._by_product[product.pk], promo.percent_off)
            stack = [c.pk for c in promo.categories.all()]
            while stack:  # la catégorie et toutes ses sous-catégories
                pk = stack.pop()
                self._by_category[pk] = max(self._by_category[pk], promo.percent_off)
                stack.extend(children[pk])

    def percent_off(self, product):
        if self._by_product is None:
            self._load_promotions()
        return max(self._by_product.get(product.pk, 0), self._by_category.get(product.category_id, 0))

    def price(self, variant):
        base = variant.unit_price
        percent = self.percent_off(variant.product)
        if not percent:
            return Price(original=base, final=base)
        # La meilleure remise s'applique (pas de cumul), arrondie au franc.
        final = (base * (100 - percent) / 100).quantize(Decimal("1"), ROUND_HALF_UP)
        return Price(original=base, final=final, percent_off=percent)

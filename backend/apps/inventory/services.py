from django.db import transaction

from apps.catalog.models import ProductVariant

from .models import StockMovement


class InsufficientStock(Exception):
    def __init__(self, variant, requested, available):
        self.variant, self.requested, self.available = variant, requested, available
        super().__init__(
            f"Stock insuffisant pour {variant} : {requested} demandé(s), {available} disponible(s)."
        )


@transaction.atomic
def adjust_stock(variant, delta, reason, *, user=None, reference="", note="", locked=False):
    """Seule porte d'entrée pour modifier un stock : verrouille la ligne,
    refuse un stock négatif et enregistre le mouvement."""
    if not locked:
        variant = ProductVariant.objects.select_for_update().get(pk=variant.pk)
    new_stock = variant.stock + delta
    if new_stock < 0:
        raise InsufficientStock(variant, -delta, variant.stock)
    variant.stock = new_stock
    variant.save(update_fields=["stock", "updated_at"])
    return StockMovement.objects.create(
        variant=variant, delta=delta, stock_after=new_stock, reason=reason,
        reference=reference, note=note, created_by=user,
    )


def lock_variants(variant_ids):
    """Verrouille des variantes dans un ordre stable (évite les interblocages)."""
    variants = (
        ProductVariant.objects.select_for_update(of=("self",))
        .select_related("product__category", "size", "color")
        .filter(pk__in=variant_ids)
        .order_by("pk")
    )
    return {v.pk: v for v in variants}

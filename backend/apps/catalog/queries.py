"""Requêtes catalogue partagées par l'API et le site web (une seule définition des règles)."""

from django.db.models import Exists, Min, OuterRef, Prefetch, Q
from django.db.models.functions import Coalesce

from .filters import ORDERINGS
from .models import Product, ProductImage, ProductVariant


def active_variants():
    return ProductVariant.objects.filter(is_active=True)


def sellable_products(tree):
    """Produits en vente, dans une catégorie visible, avec au moins une variante active.

    Annoté avec `min_price` (prix normal le plus bas) et préchargé pour l'affichage.
    """
    return (
        Product.objects.filter(is_active=True, category_id__in=tree.visible_ids())
        .annotate(min_price=Min(Coalesce("variants__price", "base_price"), filter=Q(variants__is_active=True)))
        .filter(min_price__isnull=False)
        .select_related("category")
        .prefetch_related(
            Prefetch("images", queryset=ProductImage.objects.order_by("position", "id")),
            Prefetch(
                "variants",
                queryset=active_variants().select_related("size", "color").order_by("size__position", "color__position", "id"),
                to_attr="active_variants",
            ),
        )
    )


def filter_products(queryset, tree, filters):
    """Applique les filtres validés par ProductFilterSerializer."""
    variants = active_variants()
    if "category" in filters:
        category = tree.get(filters["category"])
        if category is None:
            return queryset.none()
        queryset = queryset.filter(category_id__in=tree.descendant_ids(category))
    if filters.get("q"):
        queryset = queryset.filter(Q(name__icontains=filters["q"]) | Q(description__icontains=filters["q"]))
    # Exists() plutôt qu'une jointure : ne fausse pas le calcul du prix minimum.
    if filters.get("size"):
        queryset = queryset.filter(Exists(variants.filter(product=OuterRef("pk"), size_id=filters["size"])))
    if filters.get("color"):
        queryset = queryset.filter(Exists(variants.filter(product=OuterRef("pk"), color_id=filters["color"])))
    if filters.get("in_stock"):
        queryset = queryset.filter(Exists(variants.filter(product=OuterRef("pk"), stock__gt=0)))
    if filters.get("featured"):
        queryset = queryset.filter(is_featured=True)
    if filters.get("min_price") is not None:
        queryset = queryset.filter(min_price__gte=filters["min_price"])
    if filters.get("max_price") is not None:
        queryset = queryset.filter(min_price__lte=filters["max_price"])
    return queryset.order_by(ORDERINGS[filters.get("ordering") or "newest"], "-id")

from django.db import transaction
from rest_framework.exceptions import ValidationError

from apps.catalog.models import ProductVariant

from .models import MAX_QUANTITY_PER_LINE, Cart, CartItem


def get_cart(user):
    cart, _ = Cart.objects.get_or_create(user=user)
    return cart


def cart_items(cart):
    return list(
        cart.items.select_related(
            "variant__product__category", "variant__size", "variant__color"
        ).prefetch_related("variant__product__images")
    )


def line_issue(item):
    """Problème empêchant de commander cette ligne, ou None."""
    variant = item.variant
    if not variant.is_sellable():
        return "Cet article n'est plus disponible."
    if variant.stock == 0:
        return "Article en rupture de stock."
    if item.quantity > variant.stock:
        return f"Seulement {variant.stock} disponible(s)."
    return None


def _sellable_variant(variant_id):
    variant = (
        ProductVariant.objects.select_related("product__category").filter(pk=variant_id).first()
    )
    if variant is None or not variant.is_sellable():
        raise ValidationError({"variant": "Cet article n'est pas disponible."})
    return variant


def _check_quantity(variant, quantity):
    if quantity > MAX_QUANTITY_PER_LINE:
        raise ValidationError({"quantity": f"Au maximum {MAX_QUANTITY_PER_LINE} exemplaires par article."})
    if quantity > variant.stock:
        raise ValidationError(
            {"quantity": f"Stock insuffisant : {variant.stock} disponible(s)." if variant.stock else "Article en rupture de stock."}
        )


@transaction.atomic
def add_item(cart, variant_id, quantity):
    """Ajoute au panier (additionne si l'article y est déjà)."""
    variant = _sellable_variant(variant_id)
    item = CartItem.objects.select_for_update().filter(cart=cart, variant=variant).first()
    total = quantity + (item.quantity if item else 0)
    _check_quantity(variant, total)
    if item:
        item.quantity = total
        item.save(update_fields=["quantity", "updated_at"])
    else:
        item = CartItem.objects.create(cart=cart, variant=variant, quantity=quantity)
    return item


def set_quantity(item, quantity):
    variant = _sellable_variant(item.variant_id)
    _check_quantity(variant, quantity)
    item.quantity = quantity
    item.save(update_fields=["quantity", "updated_at"])


@transaction.atomic
def merge_items(cart, lines):
    """Fusionne un panier invité (stocké sur le téléphone) après connexion.

    Les quantités sont ramenées au stock disponible ; les articles
    indisponibles sont ignorés et signalés."""
    skipped = []
    for line in lines:
        variant = ProductVariant.objects.select_related("product__category").filter(pk=line["variant"]).first()
        if variant is None or not variant.is_sellable() or variant.stock == 0:
            skipped.append({"variant": line["variant"], "reason": "Article indisponible."})
            continue
        item, _ = CartItem.objects.select_for_update().get_or_create(
            cart=cart, variant=variant, defaults={"quantity": 0}
        )
        wanted = item.quantity + line["quantity"]
        allowed = min(wanted, variant.stock, MAX_QUANTITY_PER_LINE)
        if allowed < wanted:
            skipped.append({"variant": variant.pk, "reason": f"Quantité ramenée à {allowed}."})
        item.quantity = allowed
        item.save()
    return skipped


def cart_summary(cart, context):
    """Contenu du panier tel que l'affichent l'API et le site (prix recalculés par le serveur).

    `context` : {"request", "prices" (PriceContext), "calculator" (PriceCalculator)}.
    """
    from .serializers import CartItemSerializer

    items = cart_items(cart)
    calculator = context["calculator"]
    subtotal = sum((calculator.price(i.variant).final * i.quantity for i in items), start=0)
    return {
        "items": CartItemSerializer(items, many=True, context=context).data,
        "items_count": sum(i.quantity for i in items),
        "subtotal": context["prices"].money(subtotal),
        "can_checkout": bool(items) and all(line_issue(i) is None for i in items),
    }

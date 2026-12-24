from dataclasses import dataclass, field
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.cart.services import get_cart
from apps.catalog.pricing import PriceCalculator
from apps.currency.models import Currency
from apps.currency.services import convert_from_cdf, current_rate
from apps.inventory.models import StockMovement
from apps.inventory.services import adjust_stock, lock_variants
from apps.shipping.models import Address, PickupPoint

from .models import Order, OrderItem, OrderStatusChange

S = Order.Status

TRANSITIONS = {
    S.PENDING: {S.CONFIRMED, S.CANCELLED},
    S.CONFIRMED: {S.PROCESSING, S.CANCELLED},
    S.PROCESSING: {S.SHIPPED, S.READY_FOR_PICKUP, S.CANCELLED},
    S.SHIPPED: {S.DELIVERED},
    S.READY_FOR_PICKUP: {S.DELIVERED, S.CANCELLED},
    S.DELIVERED: set(),
    S.CANCELLED: set(),
}


class InvalidTransition(ValidationError):
    pass


@dataclass
class Line:
    variant: object
    quantity: int
    price: object  # apps.catalog.pricing.Price

    @property
    def total(self):
        return self.price.final * self.quantity


@dataclass
class Quote:
    """Montants calculés par le serveur — identiques pour le devis et la commande."""

    lines: list
    delivery_method: str
    currency: str
    rate: object = None
    subtotal: Decimal = Decimal("0")
    discount: Decimal = Decimal("0")
    shipping_fee: Decimal = Decimal("0")
    delivery: dict = field(default_factory=dict)
    coupon: object = None

    @property
    def total(self):
        return self.subtotal - self.discount + self.shipping_fee

    @property
    def amount_due(self):
        return convert_from_cdf(self.total, self.currency, self.rate)


def _delivery(user, data):
    """Vérifie le mode de livraison et prépare la copie de l'adresse."""
    method = data["delivery_method"]
    if method == Order.DeliveryMethod.HOME:
        address = (
            Address.objects.select_related("zone").filter(pk=data.get("address"), user=user).first()
        )
        if address is None:
            raise ValidationError({"address": "Choisissez une de vos adresses de livraison."})
        if not address.zone.is_active:
            raise ValidationError({"address": "Cette zone n'est plus desservie."})
        return address.zone.fee, {
            "delivery_zone": address.zone,
            "recipient_name": address.full_name,
            "recipient_phone": address.phone,
            "shipping_address": address.as_text(),
            "shipping_landmark": address.landmark,
            "delivery_latitude": address.latitude,
            "delivery_longitude": address.longitude,
        }

    point = PickupPoint.objects.filter(pk=data.get("pickup_point"), is_active=True).first()
    if point is None:
        raise ValidationError({"pickup_point": "Choisissez un point de retrait."})
    name = data.get("recipient_name") or user.get_full_name()
    phone = data.get("recipient_phone") or user.phone
    if not name or not phone:
        raise ValidationError({"recipient_phone": "Indiquez le nom et le téléphone de la personne qui retirera la commande."})
    return Decimal("0"), {
        "pickup_point": point,
        "recipient_name": name,
        "recipient_phone": phone,
        "shipping_address": f"{point.name}, {point.address}, {point.city}",
    }


def build_quote(user, data, *, variants=None):
    """Calcule le détail d'une commande à partir du panier.

    `variants` : variantes déjà verrouillées (commande réelle) ; sinon lecture simple (devis).
    """
    cart = get_cart(user)
    items = list(cart.items.select_related("variant__product__category", "variant__size", "variant__color"))
    if not items:
        raise ValidationError({"cart": "Votre panier est vide."})

    calculator = PriceCalculator()
    lines, problems = [], []
    for item in items:
        variant = variants.get(item.variant_id) if variants is not None else item.variant
        if variant is None or not variant.is_sellable():
            problems.append(f"{item.variant} n'est plus disponible.")
        elif item.quantity > variant.stock:
            problems.append(f"{variant} : {variant.stock} disponible(s), {item.quantity} demandé(s).")
        else:
            lines.append(Line(variant, item.quantity, calculator.price(variant)))
    if problems:
        raise ValidationError({"cart": problems})

    currency = data.get("currency", Currency.CDF)
    fee, delivery = _delivery(user, data)
    quote = Quote(
        lines=lines,
        delivery_method=data["delivery_method"],
        currency=currency,
        rate=current_rate() if currency != Currency.CDF else None,
        subtotal=sum((line.total for line in lines), Decimal("0")),
        shipping_fee=fee,
        delivery=delivery,
    )
    apply_discounts(user, quote, data, lock=variants is not None)
    return quote


def apply_discounts(user, quote, data, *, lock):
    """Code promo éventuel, appliqué sur le sous-total (hors livraison)."""
    from apps.promotions.services import evaluate_coupon

    if data.get("coupon"):
        quote.coupon, quote.discount = evaluate_coupon(data["coupon"], user, quote.subtotal, lock=lock)


def record_status(order, from_status, to_status, by=None, note=""):
    OrderStatusChange.objects.create(
        order=order, from_status=from_status or "", to_status=to_status, changed_by=by, note=note
    )


@transaction.atomic
def place_order(user, data):
    cart = get_cart(user)
    variant_ids = list(cart.items.values_list("variant_id", flat=True))
    variants = lock_variants(variant_ids)  # verrou : deux clients ne peuvent pas acheter la même dernière pièce
    quote = build_quote(user, data, variants=variants)

    order = Order.objects.create(
        user=user,
        subtotal_cdf=quote.subtotal,
        discount_cdf=quote.discount,
        shipping_fee_cdf=quote.shipping_fee,
        total_cdf=quote.total,
        currency=quote.currency,
        exchange_rate=quote.rate.cdf_per_usd if quote.rate else None,
        amount_due=quote.amount_due,
        delivery_method=quote.delivery_method,
        customer_note=data.get("note", ""),
        expires_at=timezone.now() + timedelta(minutes=settings.ORDER_PAYMENT_TIMEOUT_MINUTES),
        **quote.delivery,
    )
    OrderItem.objects.bulk_create(
        OrderItem(
            order=order,
            variant=line.variant,
            product_name=line.variant.product.name,
            variant_label=line.variant.label,
            sku=line.variant.sku,
            quantity=line.quantity,
            original_unit_price_cdf=line.price.original,
            unit_price_cdf=line.price.final,
            line_total_cdf=line.total,
        )
        for line in quote.lines
    )
    for line in quote.lines:
        adjust_stock(
            line.variant, -line.quantity, StockMovement.Reason.SALE,
            user=user, reference=order.reference, locked=True,
        )
    after_order_created(order, quote)
    cart.items.all().delete()
    record_status(order, None, S.PENDING, by=user)
    return order


def after_order_created(order, quote):
    from apps.promotions.services import record_redemption

    if quote.coupon is not None:
        record_redemption(order, quote.coupon, quote.discount)


@transaction.atomic
def change_status(order, new_status, *, by=None, note=""):
    order = Order.objects.select_for_update().get(pk=order.pk)
    if new_status not in TRANSITIONS[order.status]:
        raise InvalidTransition(
            {"status": f"Impossible de passer de « {order.get_status_display()} » à « {S(new_status).label} »."}
        )
    if new_status == S.SHIPPED and order.delivery_method != Order.DeliveryMethod.HOME:
        raise InvalidTransition({"status": "Une commande à retirer ne s'expédie pas : utilisez « Prête au retrait »."})
    if new_status == S.READY_FOR_PICKUP and order.delivery_method != Order.DeliveryMethod.PICKUP:
        raise InvalidTransition({"status": "Une commande livrée à domicile s'expédie."})

    now = timezone.now()
    previous = order.status
    if new_status == S.CANCELLED:
        for item in order.items.select_related("variant"):
            if item.variant is not None:
                adjust_stock(
                    item.variant, item.quantity, StockMovement.Reason.CANCELLATION,
                    user=by, reference=order.reference,
                )
        order.cancelled_at = now
        if order.payment_status == Order.PaymentStatus.PAID:
            order.payment_status = Order.PaymentStatus.REFUND_DUE
    elif new_status == S.DELIVERED:
        order.delivered_at = now
    if new_status != S.PENDING:
        order.expires_at = None

    order.status = new_status
    order.save()
    record_status(order, previous, new_status, by=by, note=note)
    return order


def cancel_by_customer(order, user):
    if not order.can_be_cancelled_by_customer:
        raise ValidationError(
            {"status": "Cette commande ne peut plus être annulée en ligne. Contactez le service client."}
        )
    return change_status(order, S.CANCELLED, by=user, note="Annulée par le client")


def expire_pending_orders(now=None):
    """Annule les commandes non payées dans le délai et remet le stock en vente."""
    now = now or timezone.now()
    expired = Order.objects.filter(status=S.PENDING, expires_at__lt=now)
    count = 0
    for order in expired:
        change_status(order, S.CANCELLED, note="Délai de paiement dépassé")
        count += 1
    return count

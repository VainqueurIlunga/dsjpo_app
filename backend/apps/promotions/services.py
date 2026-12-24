from decimal import ROUND_HALF_UP, Decimal

from rest_framework.exceptions import ValidationError

from .models import Coupon, CouponRedemption

FRANC = Decimal("1")


def round_cdf(amount):
    """Les remises sont arrondies au franc."""
    return Decimal(amount).quantize(FRANC, ROUND_HALF_UP)


def _counted_redemptions(coupon):
    # Une commande annulée libère l'utilisation du code.
    return CouponRedemption.objects.filter(coupon=coupon).exclude(order__status="cancelled")


def evaluate_coupon(code, user, subtotal, *, lock=False):
    """Vérifie un code promo et renvoie (coupon, remise en CDF)."""
    queryset = Coupon.objects.active()
    if lock:
        queryset = queryset.select_for_update()  # sérialise l'usage d'un code limité
    coupon = queryset.filter(code=(code or "").strip().upper()).first()
    if coupon is None:
        raise ValidationError({"coupon": "Ce code promo n'existe pas ou n'est plus valable."})
    if subtotal < coupon.min_subtotal_cdf:
        raise ValidationError(
            {"coupon": f"Ce code demande un achat minimum de {coupon.min_subtotal_cdf:.0f} CDF."}
        )
    used = _counted_redemptions(coupon)
    if coupon.usage_limit is not None and used.count() >= coupon.usage_limit:
        raise ValidationError({"coupon": "Ce code promo a atteint son nombre maximum d'utilisations."})
    if coupon.usage_limit_per_user is not None and used.filter(user=user).count() >= coupon.usage_limit_per_user:
        raise ValidationError({"coupon": "Vous avez déjà utilisé ce code promo."})

    if coupon.discount_type == Coupon.DiscountType.PERCENT:
        discount = subtotal * coupon.value / 100
        if coupon.max_discount_cdf is not None:
            discount = min(discount, coupon.max_discount_cdf)
    else:
        discount = coupon.value
    return coupon, round_cdf(min(discount, subtotal))


def record_redemption(order, coupon, amount):
    CouponRedemption.objects.create(coupon=coupon, order=order, user=order.user, amount_cdf=amount)

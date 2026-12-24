from decimal import ROUND_HALF_UP, Decimal

from django import template
from django.utils.html import format_html

register = template.Library()

NARROW_NBSP = " "

ORDER_STATUS_TONE = {
    "pending": "warning", "confirmed": "info", "processing": "info", "shipped": "brand",
    "ready_for_pickup": "brand", "delivered": "success", "cancelled": "muted",
}
PAYMENT_STATUS_TONE = {"unpaid": "muted", "paid": "success", "refund_due": "danger", "refunded": "muted"}
PAYMENT_TONE = {"pending": "warning", "succeeded": "success", "failed": "danger", "cancelled": "muted", "refunded": "muted"}


def format_amount(value, currency="CDF"):
    """56000 → « 56 000 CDF » ; les dollars gardent leurs centimes."""
    if value in (None, ""):
        return "—"
    value = Decimal(value)
    if currency == "CDF":
        text = f"{value.quantize(Decimal('1'), ROUND_HALF_UP):,}"
    else:
        text = f"{value.quantize(Decimal('0.01'), ROUND_HALF_UP):,}"
    return f"{text.replace(',', NARROW_NBSP)}{NARROW_NBSP}{currency}"


@register.filter
def cdf(value):
    return format_amount(value, "CDF")


@register.filter
def money(value, currency):
    return format_amount(value, currency)


def badge(label, tone):
    return format_html('<span class="dsjpo-badge dsjpo-badge--{}">{}</span>', tone, label)


@register.simple_tag
def order_status_badge(order):
    return badge(order.get_status_display(), ORDER_STATUS_TONE.get(order.status, "muted"))


@register.simple_tag
def payment_status_badge(order):
    return badge(order.get_payment_status_display(), PAYMENT_STATUS_TONE.get(order.payment_status, "muted"))


def stock_badge(stock, threshold):
    if stock == 0:
        return badge("Rupture", "danger")
    if stock <= threshold:
        return badge(f"{stock} — stock bas", "warning")
    return badge(str(stock), "success")

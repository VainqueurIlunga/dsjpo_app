from decimal import Decimal

from django import template
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.utils.formats import date_format

from apps.dashboard.templatetags.dsjpo_admin import format_amount

register = template.Library()


@register.filter
def money(value, currency=None):
    """{"amount": "56000.00", "currency": "CDF"} → « 56 000 CDF » (même format que l'administration)."""
    if value in (None, ""):
        return ""
    if isinstance(value, dict):
        return format_amount(Decimal(value["amount"]), value["currency"])
    return format_amount(value, currency or "CDF")


@register.filter
def initials(name):
    words = [w for w in str(name).split() if w]
    return "".join(w[0].upper() for w in words[:2]) or "D"


@register.simple_tag(takes_context=True)
def query_with(context, **changes):
    """Recompose l'adresse courante en changeant quelques paramètres (filtres, page)."""
    params = context["request"].GET.copy()
    for key, value in changes.items():
        if value in (None, ""):
            params.pop(key, None)
        else:
            params[key] = value
    if "page" not in changes:
        params.pop("page", None)
    encoded = params.urlencode()
    return f"?{encoded}" if encoded else "?"


@register.filter
def isodate(value, fmt="j F Y à H:i"):
    """Date ISO renvoyée par un sérialiseur → « 17 novembre 2026 à 16:11 » (heure de la boutique)."""
    parsed = parse_datetime(value) if isinstance(value, str) else value
    if parsed is None:
        return ""
    return date_format(timezone.localtime(parsed), fmt)

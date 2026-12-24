from django.conf import settings

from apps.cart.models import CartItem
from apps.catalog.tree import CategoryTree

from .utils import get_currency


def storefront(request):
    count = 0
    if request.user.is_authenticated:
        count = sum(CartItem.objects.filter(cart__user=request.user).values_list("quantity", flat=True))
    # Le menu n'est utile qu'au site (pas à l'administration ni à l'API).
    menu = CategoryTree().roots() if request.resolver_match and request.resolver_match.namespace == "storefront" else []
    return {"cart_count": count, "currency": get_currency(request), "menu_categories": menu, "shop_city": settings.SHOP_CITY}

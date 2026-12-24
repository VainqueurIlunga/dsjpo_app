import threading
from decimal import Decimal

import pytest
from django.db import connection
from rest_framework.exceptions import ValidationError

from apps.accounts.models import User
from apps.cart.services import add_item, get_cart
from apps.catalog.models import Category, Product, ProductVariant
from apps.orders import services
from apps.orders.models import Order
from apps.shipping.models import PickupPoint


@pytest.mark.django_db(transaction=True)
def test_last_item_cannot_be_sold_twice():
    category = Category.objects.create(name="Femme")
    product = Product.objects.create(name="Pièce unique", category=category, base_price=Decimal("10000"))
    variant = ProductVariant.objects.create(product=product, stock=1)
    point = PickupPoint.objects.create(name="Boutique", city="Lubumbashi", address="Av. 1")

    buyers = []
    for i in range(2):
        buyer = User.objects.create_user(
            email=f"client{i}@example.com", password="x", first_name="C", last_name=str(i), phone="+243800000000"
        )
        add_item(get_cart(buyer), variant.pk, 1)
        buyers.append(buyer)

    barrier = threading.Barrier(2)
    results = []

    def buy(user):
        try:
            barrier.wait()
            services.place_order(user, {"delivery_method": "pickup", "pickup_point": point.pk})
            results.append("ok")
        except ValidationError:
            results.append("refused")
        finally:
            connection.close()

    threads = [threading.Thread(target=buy, args=(b,)) for b in buyers]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert sorted(results) == ["ok", "refused"]
    variant.refresh_from_db()
    assert variant.stock == 0
    assert Order.objects.count() == 1

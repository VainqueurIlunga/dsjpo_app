from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.management import call_command
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.cart.services import add_item, get_cart
from apps.inventory.models import StockMovement
from apps.orders import services
from apps.orders.models import Order

pytestmark = pytest.mark.django_db

ORDERS = "/api/v1/orders/"


@pytest.fixture
def filled_cart(user, catalog):
    cart = get_cart(user)
    add_item(cart, catalog["robe_s_noir"].pk, 2)  # 2 × 56 000
    add_item(cart, catalog["chemise_m"].pk, 1)    # 1 × 28 000
    return cart


def home(shipping, **extra):
    return {"delivery_method": "home", "address": shipping["adresse"].pk, "payment_method": "sandbox", **extra}


def pickup(shipping, **extra):
    return {"delivery_method": "pickup", "pickup_point": shipping["boutique"].pk, "payment_method": "sandbox", **extra}


class TestQuote:
    def test_preview_gives_server_side_totals_without_ordering(self, auth_api, filled_cart, shipping, catalog):
        response = auth_api.post(f"{ORDERS}preview/", home(shipping), format="json")
        assert response.status_code == 200
        assert response.data["subtotal"]["amount"] == "140000.00"
        assert response.data["shipping_fee"]["amount"] == "5600.00"
        assert response.data["total"]["amount"] == "145600.00"
        assert not Order.objects.exists()
        catalog["robe_s_noir"].refresh_from_db()
        assert catalog["robe_s_noir"].stock == 5

    def test_preview_in_usd(self, auth_api, filled_cart, shipping):
        data = auth_api.post(f"{ORDERS}preview/", home(shipping, currency="USD"), format="json").data
        assert data["amount_due"] == {"amount": "52.00", "currency": "USD"}  # 145 600 / 2 800
        assert data["exchange_rate"] == Decimal("2800.0000")


class TestPlaceOrder:
    def test_home_delivery_order(self, auth_api, user, filled_cart, shipping, catalog):
        response = auth_api.post(ORDERS, home(shipping, note="Appeler avant"), format="json")
        assert response.status_code == 201
        data = response.data
        assert data["reference"].startswith("DSJ-")
        assert data["status"] == "pending" and data["payment_status"] == "unpaid"
        assert data["total"]["amount"] == "145600.00"
        assert data["amount_due"] == {"amount": "145600.00", "currency": "CDF"}
        assert data["shipping_landmark"] == "Face à la pharmacie"
        assert [i["sku"] for i in data["items"]] == ["ROBE-AUDACE-S-NOIR", "CHEMISE-OSE-M-BLEU"]

        # Stock décompté et tracé, panier vidé.
        catalog["robe_s_noir"].refresh_from_db()
        assert catalog["robe_s_noir"].stock == 3
        assert StockMovement.objects.filter(reason="sale", reference=data["reference"]).count() == 2
        assert not filled_cart.items.exists()

    def test_usd_order_freezes_rate_and_amount(self, auth_api, filled_cart, shipping):
        from apps.currency.models import ExchangeRate

        data = auth_api.post(ORDERS, home(shipping, currency="USD"), format="json").data
        ExchangeRate.objects.create(cdf_per_usd=Decimal("3000"))  # le taux change après coup
        order = Order.objects.get(reference=data["reference"])
        assert order.exchange_rate == Decimal("2800") and order.amount_due == Decimal("52.00")

    def test_pickup_order_is_free_and_uses_profile_phone(self, auth_api, user, filled_cart, shipping):
        user.phone = "+243899999999"
        user.save()
        data = auth_api.post(ORDERS, pickup(shipping), format="json").data
        assert data["shipping_fee"]["amount"] == "0.00"
        assert data["recipient_phone"] == "+243899999999"

    def test_pickup_without_phone_is_refused(self, auth_api, filled_cart, shipping):
        response = auth_api.post(ORDERS, pickup(shipping), format="json")
        assert response.status_code == 400 and "recipient_phone" in response.data

    def test_empty_cart_is_refused(self, auth_api, shipping, catalog):
        assert auth_api.post(ORDERS, home(shipping), format="json").status_code == 400

    def test_someone_elses_address_is_refused(self, auth_api, filled_cart, shipping):
        from apps.accounts.models import User
        from apps.shipping.models import Address

        other = User.objects.create_user(email="autre@example.com", password="x")
        theirs = Address.objects.create(user=other, full_name="X", phone="+243800000000", zone=shipping["kampemba"], street="Y")
        response = auth_api.post(ORDERS, home(shipping, address=theirs.pk), format="json")
        assert response.status_code == 400

    def test_stock_sold_out_meanwhile_blocks_whole_order(self, auth_api, filled_cart, shipping, catalog):
        variant = catalog["robe_s_noir"]
        variant.stock = 1
        variant.save()
        response = auth_api.post(ORDERS, home(shipping), format="json")
        assert response.status_code == 400 and "cart" in response.data
        assert not Order.objects.exists()
        catalog["chemise_m"].refresh_from_db()
        assert catalog["chemise_m"].stock == 10  # rien n'a été décompté

    def test_price_is_frozen_after_order(self, auth_api, filled_cart, shipping, catalog):
        reference = auth_api.post(ORDERS, home(shipping), format="json").data["reference"]
        catalog["robe"].base_price = Decimal("99000")
        catalog["robe"].save()
        assert auth_api.get(f"{ORDERS}{reference}/").data["total"]["amount"] == "145600.00"


class TestOrderAccess:
    def test_list_and_detail_are_private(self, auth_api, filled_cart, shipping):
        from rest_framework.test import APIClient

        from apps.accounts.models import User

        reference = auth_api.post(ORDERS, home(shipping), format="json").data["reference"]
        assert [o["reference"] for o in auth_api.get(ORDERS).data["results"]] == [reference]

        other = User.objects.create_user(email="autre@example.com", password="x")
        intruder = APIClient()
        intruder.force_authenticate(other)
        assert intruder.get(f"{ORDERS}{reference}/").status_code == 404
        assert APIClient().get(ORDERS).status_code == 401


class TestStatusFlow:
    def make_order(self, user, data):
        return services.place_order(user, data)

    def test_customer_cancel_restocks(self, auth_api, user, filled_cart, shipping, catalog):
        order = self.make_order(user, home(shipping))
        response = auth_api.post(f"{ORDERS}{order.reference}/cancel/")
        assert response.status_code == 200 and response.data["status"] == "cancelled"
        catalog["robe_s_noir"].refresh_from_db()
        assert catalog["robe_s_noir"].stock == 5
        assert [h["to_status"] for h in response.data["history"]] == ["pending", "cancelled"]

    def test_customer_cannot_cancel_once_in_preparation(self, auth_api, user, filled_cart, shipping):
        order = self.make_order(user, home(shipping))
        services.change_status(order, Order.Status.CONFIRMED)
        services.change_status(order, Order.Status.PROCESSING)
        assert auth_api.post(f"{ORDERS}{order.reference}/cancel/").status_code == 400

    def test_full_home_delivery_flow(self, user, filled_cart, shipping):
        order = self.make_order(user, home(shipping))
        for status in ["confirmed", "processing", "shipped", "delivered"]:
            order = services.change_status(order, status)
        assert order.delivered_at is not None and order.expires_at is None

    def test_invalid_transitions(self, user, filled_cart, shipping):
        order = self.make_order(user, home(shipping))
        with pytest.raises(ValidationError):
            services.change_status(order, Order.Status.DELIVERED)
        services.change_status(order, Order.Status.CONFIRMED)
        services.change_status(order, Order.Status.PROCESSING)
        with pytest.raises(ValidationError):
            services.change_status(order, Order.Status.READY_FOR_PICKUP)  # livraison à domicile

    def test_cancelling_a_paid_order_flags_refund(self, user, filled_cart, shipping):
        order = self.make_order(user, home(shipping))
        Order.objects.filter(pk=order.pk).update(payment_status=Order.PaymentStatus.PAID)
        order = services.change_status(order, Order.Status.CANCELLED)
        assert order.payment_status == Order.PaymentStatus.REFUND_DUE

    def test_expired_orders_are_cancelled_and_restocked(self, user, filled_cart, shipping, catalog):
        order = self.make_order(user, home(shipping))
        Order.objects.filter(pk=order.pk).update(expires_at=timezone.now() - timedelta(minutes=1))
        call_command("expire_orders", stdout=open("/dev/null", "w"))
        order.refresh_from_db()
        assert order.status == "cancelled"
        catalog["robe_s_noir"].refresh_from_db()
        assert catalog["robe_s_noir"].stock == 5


class TestAdmin:
    def test_admin_status_action(self, admin_client, user, filled_cart, shipping):
        order = services.place_order(user, home(shipping))
        services.change_status(order, Order.Status.CONFIRMED)
        response = admin_client.post(
            "/admin/orders/order/", {"action": "mark_processing", "_selected_action": [order.pk]}
        )
        assert response.status_code == 302
        order.refresh_from_db()
        assert order.status == "processing"

    def test_admin_pages_render(self, admin_client, user, filled_cart, shipping):
        order = services.place_order(user, home(shipping))
        assert admin_client.get("/admin/orders/order/").status_code == 200
        assert admin_client.get(f"/admin/orders/order/{order.pk}/change/").status_code == 200

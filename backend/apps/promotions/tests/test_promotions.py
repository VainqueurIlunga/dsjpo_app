from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.cart.services import add_item, get_cart
from apps.orders.models import Order
from apps.orders.services import change_status
from apps.promotions.models import CatalogPromotion, Coupon

pytestmark = pytest.mark.django_db

PRODUCTS = "/api/v1/catalog/products/"
ORDERS = "/api/v1/orders/"


def promo(percent, **links):
    p = CatalogPromotion.objects.create(name=f"-{percent}%", percent_off=Decimal(percent))
    for field, objs in links.items():
        getattr(p, field).set(objs)
    return p


def product(api, slug):
    return api.get(f"{PRODUCTS}{slug}/").data


class TestCatalogPromotions:
    def test_category_promotion_applies_to_subcategories_with_strikethrough(self, api, catalog):
        promo(20, categories=[catalog["femme"]])
        data = product(api, "robe-audace")
        assert data["price"]["amount"] == "44800.00"  # 56 000 − 20 %
        assert data["original_price"]["amount"] == "56000.00"
        assert product(api, "chemise-ose")["original_price"] is None  # Homme : pas de remise

    def test_best_promotion_wins_without_stacking(self, api, catalog):
        promo(10, categories=[catalog["femme"]])
        promo(25, products=[catalog["robe"]])
        assert product(api, "robe-audace")["price"]["amount"] == "42000.00"

    def test_expired_future_and_inactive_promotions_are_ignored(self, api, catalog):
        now = timezone.now()
        CatalogPromotion.objects.create(name="Passée", percent_off=50, ends_at=now - timedelta(days=1)).products.add(catalog["robe"])
        CatalogPromotion.objects.create(name="Future", percent_off=50, starts_at=now + timedelta(days=1)).products.add(catalog["robe"])
        CatalogPromotion.objects.create(name="Off", percent_off=50, is_active=False).products.add(catalog["robe"])
        assert product(api, "robe-audace")["original_price"] is None

    def test_promotion_flows_into_cart_and_order(self, auth_api, user, catalog, shipping):
        promo(20, products=[catalog["chemise"]])
        add_item(get_cart(user), catalog["chemise_m"].pk, 1)
        assert auth_api.get("/api/v1/cart/").data["subtotal"]["amount"] == "22400.00"

        order = auth_api.post(ORDERS, {
            "delivery_method": "home", "address": shipping["adresse"].pk, "payment_method": "cash_on_delivery",
        }, format="json").data
        item = order["items"][0]
        assert item["unit_price"]["amount"] == "22400.00"
        assert item["original_unit_price"]["amount"] == "28000.00"

    def test_active_promotions_endpoint(self, api, catalog):
        promo(15, categories=[catalog["homme"]])
        assert [p["name"] for p in api.get("/api/v1/promotions/").data] == ["-15%"]


@pytest.fixture
def cart(user, catalog):
    add_item(get_cart(user), catalog["robe_s_noir"].pk, 2)  # 112 000 CDF


def checkout(api, shipping, **extra):
    data = {"delivery_method": "home", "address": shipping["adresse"].pk, "payment_method": "cash_on_delivery", **extra}
    return api.post(ORDERS, data, format="json")


class TestCoupons:
    def test_percent_coupon_with_cap(self, auth_api, cart, shipping):
        Coupon.objects.create(code="osez10", discount_type="percent", value=10, max_discount_cdf=8000)
        data = auth_api.post(f"{ORDERS}preview/", {
            "delivery_method": "home", "address": shipping["adresse"].pk, "coupon": "OSEZ10",
        }, format="json").data
        assert data["discount"]["amount"] == "8000.00"  # 10 % = 11 200, plafonné à 8 000
        assert data["total"]["amount"] == "109600.00"  # 112 000 − 8 000 + 5 600

    def test_fixed_coupon_recorded_on_order(self, auth_api, cart, shipping):
        coupon = Coupon.objects.create(code="BIENVENUE", discount_type="fixed", value=5000)
        data = checkout(auth_api, shipping, coupon="bienvenue").data
        assert data["discount"]["amount"] == "5000.00"
        assert coupon.redemptions.get().amount_cdf == Decimal("5000")

    def test_minimum_subtotal(self, auth_api, cart, shipping):
        Coupon.objects.create(code="GROS", discount_type="fixed", value=5000, min_subtotal_cdf=200000)
        response = checkout(auth_api, shipping, coupon="GROS")
        assert response.status_code == 400 and "coupon" in response.data
        assert not Order.objects.exists()

    def test_unknown_or_expired_code(self, auth_api, cart, shipping):
        Coupon.objects.create(code="VIEUX", discount_type="fixed", value=1, ends_at=timezone.now() - timedelta(hours=1),
                              starts_at=timezone.now() - timedelta(days=2))
        assert checkout(auth_api, shipping, coupon="VIEUX").status_code == 400
        assert checkout(auth_api, shipping, coupon="NIMPORTE").status_code == 400

    def test_once_per_customer_and_cancellation_frees_it(self, auth_api, user, catalog, cart, shipping):
        Coupon.objects.create(code="UNEFOIS", discount_type="fixed", value=1000)
        first = checkout(auth_api, shipping, coupon="UNEFOIS").data
        add_item(get_cart(user), catalog["robe_s_noir"].pk, 1)
        assert checkout(auth_api, shipping, coupon="UNEFOIS").status_code == 400

        change_status(Order.objects.get(reference=first["reference"]), Order.Status.CANCELLED)
        assert checkout(auth_api, shipping, coupon="UNEFOIS").status_code == 201

    def test_global_usage_limit(self, auth_api, cart, shipping):
        from apps.accounts.models import User

        coupon = Coupon.objects.create(code="LIMITE", discount_type="fixed", value=1000, usage_limit=1)
        other = User.objects.create_user(email="b@example.com", password="x")
        coupon.redemptions.create(order=Order.objects.create(
            user=other, delivery_method="pickup", recipient_name="B", recipient_phone="+243800000000"
        ), user=other, amount_cdf=1000)
        assert checkout(auth_api, shipping, coupon="LIMITE").status_code == 400

    def test_discount_never_exceeds_subtotal(self, auth_api, cart, shipping):
        Coupon.objects.create(code="ENORME", discount_type="fixed", value=999999)
        data = checkout(auth_api, shipping, coupon="ENORME").data
        assert data["discount"]["amount"] == "112000.00"
        assert data["total"]["amount"] == "5600.00"  # reste la livraison

    def test_check_endpoint(self, auth_api, cart):
        Coupon.objects.create(code="OSEZ10", discount_type="percent", value=10, description="10 % sur tout")
        data = auth_api.post("/api/v1/promotions/coupons/check/", {"code": "osez10"}, format="json").data
        assert data["discount"] == {"amount": "11200.00", "currency": "CDF"}


@pytest.mark.parametrize("url", [
    "/admin/promotions/catalogpromotion/", "/admin/promotions/catalogpromotion/add/",
    "/admin/promotions/coupon/", "/admin/promotions/coupon/add/",
])
def test_admin_pages_render(admin_client, url):
    assert admin_client.get(url).status_code == 200

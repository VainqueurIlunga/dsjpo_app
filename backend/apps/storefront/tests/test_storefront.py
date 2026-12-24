from decimal import Decimal

import pytest
from django.test import Client

from apps.cart.services import add_item, get_cart
from apps.orders.models import Order
from apps.promotions.models import CatalogPromotion, Coupon
from apps.shipping.models import Address
from conftest import PASSWORD

pytestmark = pytest.mark.django_db


@pytest.fixture
def web(user):
    client = Client()
    client.force_login(user)
    return client


def text(response):
    return response.content.decode()


NBSP = " "


class TestBrowsing:
    def test_home_shows_brand_and_products(self, client, catalog):
        html = text(client.get("/"))
        assert "De rien, je suis partie, j’ai osé." in html
        assert "Robe Audace" in html and "Chemise Ose" in html
        assert f"56{NBSP}000{NBSP}CDF" in html
        assert "Prototype" not in html  # produit désactivé

    def test_catalog_category_includes_subcategories(self, client, catalog):
        html = text(client.get("/boutique/femme/"))
        assert "Robe Audace" in html and "Chemise Ose" not in html
        assert client.get("/boutique/inconnue/").status_code == 404

    def test_search_filters_and_sort(self, client, catalog):
        assert "Robe Audace" in text(client.get("/boutique/?q=audace"))
        assert "Robe Audace" not in text(client.get("/boutique/?q=chemise"))
        html = text(client.get("/boutique/?ordering=price"))
        assert html.index("Chemise Ose") < html.index("Robe Audace")
        assert client.get("/boutique/?ordering=nimporte").status_code == 200  # filtre invalide ignoré

    def test_product_page(self, client, catalog):
        response = client.get("/produit/robe-audace/")
        assert response.status_code == 200
        assert '<script id="variants-data" type="application/json">' in text(response)
        assert client.get("/produit/prototype/").status_code == 404

    def test_usd_display_and_same_prices_as_api(self, client, catalog):
        CatalogPromotion.objects.create(name="Test", percent_off=Decimal("20")).products.add(catalog["chemise"])
        for currency in ("CDF", "USD"):
            client.post("/devise/", {"currency": currency, "next": "/"})
            html = text(client.get("/boutique/"))
            api = client.get(f"/api/v1/catalog/products/?currency={currency}").json()["results"]
            for product in api:
                amount = Decimal(product["price"]["amount"])
                shown = f"{amount:,.0f}" if currency == "CDF" else f"{amount:,.2f}"
                assert f"{shown.replace(',', NBSP)}{NBSP}{currency}" in html, (currency, product["name"])
        assert f"8.00{NBSP}USD" in html  # 22 400 CDF / 2 800

    def test_unsafe_redirect_after_currency_switch_is_refused(self, client, catalog):
        response = client.post("/devise/", {"currency": "USD", "next": "https://pirate.example/"})
        assert response.url == "/"


class TestCart:
    def test_add_to_cart_requires_login(self, client, catalog):
        response = client.post("/produit/robe-audace/", {"color": catalog["noir"].pk, "size": catalog["s"].pk})
        assert response.status_code == 302 and response.url.startswith("/connexion/")

    def test_add_update_remove(self, web, user, catalog):
        web.post("/produit/robe-audace/", {"color": catalog["noir"].pk, "size": catalog["s"].pk})
        cart = get_cart(user)
        item = cart.items.get()
        assert item.variant == catalog["robe_s_noir"]
        assert "Robe Audace" in text(web.get("/panier/"))

        web.post("/panier/", {"item": item.pk, "quantity": 3})
        item.refresh_from_db()
        assert item.quantity == 3
        web.post("/panier/", {"item": item.pk, "quantity": 99})  # au-delà du stock : refusé
        item.refresh_from_db()
        assert item.quantity == 3
        web.post("/panier/", {"item": item.pk, "action": "remove"})
        assert not cart.items.exists()

    def test_unavailable_combination_is_refused(self, web, user, catalog):
        web.post("/produit/robe-audace/", {"color": catalog["noir"].pk, "size": catalog["m"].pk})  # stock 0
        assert not get_cart(user).items.exists()

    def test_cannot_touch_another_cart(self, web, catalog):
        from apps.accounts.models import User

        other = User.objects.create_user(email="autre@example.com", password="x")
        item = add_item(get_cart(other), catalog["chemise_m"].pk, 1)
        assert web.post("/panier/", {"item": item.pk, "action": "remove"}).status_code == 404


class TestCheckout:
    @pytest.fixture
    def ready(self, user, catalog, shipping):
        add_item(get_cart(user), catalog["robe_s_noir"].pk, 2)

    def test_checkout_shows_server_quote(self, web, ready):
        html = text(web.get("/commande/"))
        assert f"117{NBSP}600{NBSP}CDF" in html  # 112 000 + 5 600

    def test_place_cash_order_with_coupon(self, web, user, ready, shipping):
        Coupon.objects.create(code="OSEZ10", discount_type="percent", value=10)
        response = web.post("/commande/", {
            "action": "place", "delivery_method": "home", "address": shipping["adresse"].pk,
            "currency": "CDF", "payment_method": "cash_on_delivery", "coupon": "osez10",
        })
        order = Order.objects.get()
        assert response.url == f"/compte/commandes/{order.reference}/?nouvelle=1"
        assert order.discount_cdf == Decimal("11200") and order.status == "confirmed"
        assert "Votre commande est enregistrée." in text(web.get(response.url))
        assert not get_cart(user).items.exists()

    def test_invalid_coupon_is_shown_and_nothing_is_ordered(self, web, ready, shipping):
        html = text(web.post("/commande/", {
            "action": "place", "delivery_method": "home", "address": shipping["adresse"].pk,
            "currency": "CDF", "payment_method": "cash_on_delivery", "coupon": "FAUX",
        }))
        assert "existe pas ou n" in html  # message du serveur (apostrophe échappée en HTML)
        assert not Order.objects.exists()

    def test_usd_payment(self, web, ready, shipping):
        web.post("/commande/", {
            "action": "place", "delivery_method": "home", "address": shipping["adresse"].pk,
            "currency": "USD", "payment_method": "sandbox",
        })
        order = Order.objects.get()
        assert order.currency == "USD" and order.amount_due == Decimal("42.00") and order.status == "pending"

    def test_customer_cancels_order(self, web, user, ready, shipping, catalog):
        web.post("/commande/", {"action": "place", "delivery_method": "pickup", "pickup_point": shipping["boutique"].pk,
                                "recipient_phone": "+243811111111", "currency": "CDF", "payment_method": "sandbox"})
        order = Order.objects.get()
        web.post(f"/compte/commandes/{order.reference}/", {"action": "cancel"})
        order.refresh_from_db()
        assert order.status == "cancelled"
        catalog["robe_s_noir"].refresh_from_db()
        assert catalog["robe_s_noir"].stock == 5

    def test_orders_are_private(self, client, ready, shipping, user):
        from apps.accounts.models import User
        from apps.orders.services import place_order

        order = place_order(user, {"delivery_method": "home", "address": shipping["adresse"].pk})
        intruder = User.objects.create_user(email="intrus@example.com", password="x")
        client.force_login(intruder)
        assert client.get(f"/compte/commandes/{order.reference}/").status_code == 404


class TestAccount:
    def test_register_logs_in_and_uses_api_rules(self, client, db):
        response = client.post("/inscription/", {"email": "Nouvelle@Example.com", "password": PASSWORD, "first_name": "Ami", "last_name": "Kanku"})
        assert response.status_code == 302
        assert client.get("/compte/").status_code == 200
        client.logout()
        html = text(client.post("/inscription/", {"email": "nouvelle@example.com", "password": "123", "first_name": "A", "last_name": "B"}))
        assert "Un compte existe déjà avec cette adresse e-mail." in html

    def test_login_and_logout(self, client, user):
        response = client.post("/connexion/", {"username": "AWA@example.com", "password": PASSWORD})
        assert response.status_code == 302
        assert client.post("/deconnexion/").status_code == 302
        assert client.get("/compte/").status_code == 302

    def test_add_address_first_is_default(self, web, user, shipping):
        Address.objects.filter(user=user).delete()
        web.post("/compte/adresses/nouvelle/", {"full_name": "Awa", "phone": "+243812345678", "zone": shipping["kenya"].pk, "street": "Av. 1"})
        assert Address.objects.get(user=user).is_default

    def test_login_rate_limit(self, client, user):
        from django.core.cache import cache

        cache.clear()
        for _ in range(10):
            client.post("/connexion/", {"username": user.email, "password": "faux"})
        response = client.post("/connexion/", {"username": user.email, "password": PASSWORD})
        assert response.status_code == 302 and "/connexion/" in response.url  # bloqué malgré le bon mot de passe
        cache.clear()


def test_admin_links_to_site(admin_client):
    assert 'href="/"' in admin_client.get("/admin/").content.decode()

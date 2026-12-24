import pytest

pytestmark = pytest.mark.django_db

CART = "/api/v1/cart/"
ITEMS = "/api/v1/cart/items/"
MERGE = "/api/v1/cart/merge/"


def add(api, variant, quantity=1):
    return api.post(ITEMS, {"variant": variant.pk, "quantity": quantity}, format="json")


def test_cart_requires_login(api, catalog):
    assert api.get(CART).status_code == 401


def test_empty_cart(auth_api, catalog):
    data = auth_api.get(CART).data
    assert data["items"] == [] and data["items_count"] == 0
    assert data["subtotal"] == {"amount": "0.00", "currency": "CDF"}
    assert data["can_checkout"] is False


def test_add_items_and_compute_subtotal(auth_api, catalog):
    add(auth_api, catalog["robe_s_noir"], 2)
    response = add(auth_api, catalog["chemise_m"])
    assert response.status_code == 201
    data = response.data
    assert data["items_count"] == 3
    assert data["subtotal"]["amount"] == "140000.00"  # 2 × 56 000 + 28 000
    assert data["can_checkout"] is True
    line = data["items"][0]
    assert line["sku"] == "ROBE-AUDACE-S-NOIR" and line["line_total"]["amount"] == "112000.00"


def test_adding_same_variant_increments_quantity(auth_api, catalog):
    add(auth_api, catalog["robe_s_noir"], 2)
    data = add(auth_api, catalog["robe_s_noir"], 1).data
    assert len(data["items"]) == 1 and data["items"][0]["quantity"] == 3


def test_cannot_exceed_stock(auth_api, catalog):
    add(auth_api, catalog["robe_s_noir"], 4)
    response = add(auth_api, catalog["robe_s_noir"], 2)  # 6 > 5 en stock
    assert response.status_code == 400 and "quantity" in response.data


def test_cannot_add_out_of_stock_or_hidden_items(auth_api, catalog):
    assert add(auth_api, catalog["robe_m_noir"]).status_code == 400  # stock 0
    catalog["robe"].is_active = False
    catalog["robe"].save()
    assert add(auth_api, catalog["robe_s_noir"]).status_code == 400
    assert auth_api.post(ITEMS, {"variant": 999999}, format="json").status_code == 400


def test_subtotal_in_usd(auth_api, catalog):
    add(auth_api, catalog["chemise_m"], 1)
    assert auth_api.get(CART, {"currency": "USD"}).data["subtotal"] == {"amount": "10.00", "currency": "USD"}


def test_update_and_remove_item(auth_api, catalog):
    item_id = add(auth_api, catalog["robe_s_noir"], 1).data["items"][0]["id"]
    data = auth_api.patch(f"{ITEMS}{item_id}/", {"quantity": 3}, format="json").data
    assert data["items"][0]["quantity"] == 3
    assert auth_api.patch(f"{ITEMS}{item_id}/", {"quantity": 9}, format="json").status_code == 400
    assert auth_api.delete(f"{ITEMS}{item_id}/").data["items"] == []


def test_cannot_touch_someone_elses_cart(auth_api, catalog):
    from apps.accounts.models import User
    from apps.cart.services import add_item, get_cart

    other = User.objects.create_user(email="autre@example.com", password="x")
    item = add_item(get_cart(other), catalog["chemise_m"].pk, 1)
    assert auth_api.patch(f"{ITEMS}{item.pk}/", {"quantity": 2}, format="json").status_code == 404
    assert auth_api.delete(f"{ITEMS}{item.pk}/").status_code == 404


def test_price_change_is_reflected_immediately(auth_api, catalog):
    add(auth_api, catalog["chemise_m"], 1)
    catalog["chemise"].base_price = 30000
    catalog["chemise"].save()
    assert auth_api.get(CART).data["subtotal"]["amount"] == "30000.00"


def test_stock_drop_flags_line_and_blocks_checkout(auth_api, catalog):
    add(auth_api, catalog["robe_s_noir"], 4)
    variant = catalog["robe_s_noir"]
    variant.stock = 1
    variant.save()
    data = auth_api.get(CART).data
    assert data["items"][0]["issue"] == "Seulement 1 disponible(s)."
    assert data["can_checkout"] is False


def test_clear_cart(auth_api, catalog):
    add(auth_api, catalog["chemise_m"], 1)
    assert auth_api.delete(CART).status_code == 204
    assert auth_api.get(CART).data["items"] == []


def test_merge_guest_cart(auth_api, catalog):
    add(auth_api, catalog["robe_s_noir"], 2)
    response = auth_api.post(MERGE, {"items": [
        {"variant": catalog["robe_s_noir"].pk, "quantity": 5},   # 2 + 5 > 5 en stock → 5
        {"variant": catalog["robe_m_noir"].pk, "quantity": 1},   # rupture → ignoré
        {"variant": catalog["chemise_m"].pk, "quantity": 1},
    ]}, format="json")
    assert response.status_code == 200
    quantities = {i["sku"]: i["quantity"] for i in response.data["cart"]["items"]}
    assert quantities == {"ROBE-AUDACE-S-NOIR": 5, "CHEMISE-OSE-M-BLEU": 1}
    assert len(response.data["skipped"]) == 2

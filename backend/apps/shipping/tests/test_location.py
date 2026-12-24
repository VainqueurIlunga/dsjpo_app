from decimal import Decimal

import pytest
from django.test import Client

from apps.cart.services import add_item, get_cart
from apps.orders.models import Order
from apps.orders.services import place_order
from apps.shipping.models import Address

pytestmark = pytest.mark.django_db

ADDRESSES = "/api/v1/shipping/addresses/"
# Lubumbashi, place de la Poste (exemple).
LAT, LNG = "-11.664700", "27.479400"


def payload(shipping, **extra):
    return {"full_name": "Awa", "phone": "+243812345678", "zone": shipping["kampemba"].pk, "street": "Av. Mama Yemo 12", **extra}


def test_address_with_gps_position(auth_api, shipping):
    response = auth_api.post(ADDRESSES, payload(shipping, latitude=LAT, longitude=LNG), format="json")
    assert response.status_code == 201
    assert response.data["latitude"] == LAT and response.data["longitude"] == LNG
    assert response.data["map_url"] == f"https://www.google.com/maps/search/?api=1&query={LAT},{LNG}"


def test_position_is_optional(auth_api, shipping):
    response = auth_api.post(ADDRESSES, payload(shipping), format="json")
    assert response.status_code == 201 and response.data["latitude"] is None and response.data["map_url"] == ""


@pytest.mark.parametrize("coords", [{"latitude": LAT}, {"latitude": "95", "longitude": LNG}, {"latitude": LAT, "longitude": "200"}])
def test_incomplete_or_invalid_positions_are_refused(auth_api, shipping, coords):
    assert auth_api.post(ADDRESSES, payload(shipping, **coords), format="json").status_code == 400


def test_order_keeps_a_copy_of_the_position(auth_api, user, catalog, shipping):
    address = Address.objects.create(user=user, full_name="Awa", phone="+243812345678", zone=shipping["kampemba"],
                                     street="Av. 1", latitude=Decimal(LAT), longitude=Decimal(LNG))
    add_item(get_cart(user), catalog["chemise_m"].pk, 1)
    order = place_order(user, {"delivery_method": "home", "address": address.pk})
    address.latitude = address.longitude = None  # le client modifie ensuite son adresse
    address.save()
    order.refresh_from_db()
    assert order.delivery_latitude == Decimal(LAT) and order.map_url.endswith(f"{LAT},{LNG}")
    assert auth_api.get(f"/api/v1/orders/{order.reference}/").data["map_url"] == order.map_url


def test_admin_shows_map_link_and_slip_has_qr_code(admin_client, user, catalog, shipping):
    address = Address.objects.create(user=user, full_name="Awa", phone="+243812345678", zone=shipping["kampemba"],
                                     street="Av. 1", latitude=Decimal(LAT), longitude=Decimal(LNG))
    add_item(get_cart(user), catalog["chemise_m"].pk, 1)
    order = place_order(user, {"delivery_method": "home", "address": address.pk})
    assert "Ouvrir dans Google Maps" in admin_client.get(f"/admin/orders/order/{order.pk}/change/").content.decode()
    slip = admin_client.get(f"/admin/orders/order/{order.pk}/slip/").content.decode()
    assert "<svg" in slip and "Scannez pour l’itinéraire" in slip


def test_slip_without_position_has_no_qr(admin_client, user, catalog, shipping):
    add_item(get_cart(user), catalog["chemise_m"].pk, 1)
    order = place_order(user, {"delivery_method": "home", "address": shipping["adresse"].pk})
    assert "Scannez" not in admin_client.get(f"/admin/orders/order/{order.pk}/slip/").content.decode()


def test_website_address_form_saves_position(user, shipping):
    web = Client()
    web.force_login(user)
    page = web.get("/compte/adresses/nouvelle/").content.decode()
    assert 'id="map"' in page and "leaflet.js" in page and "Utiliser ma position actuelle" in page
    # Nombres lisibles par JavaScript : point décimal, jamais la virgule française.
    assert 'data-lat="-11.6647"' in page and 'data-lng="27.4794"' in page
    web.post("/compte/adresses/nouvelle/", {**payload(shipping), "latitude": LAT, "longitude": LNG})
    saved = Address.objects.filter(user=user).latest("created_at")
    assert saved.latitude == Decimal(LAT)
    web.post("/compte/adresses/nouvelle/", {**payload(shipping, street="Sans GPS"), "latitude": "", "longitude": ""})
    assert Address.objects.get(street="Sans GPS").latitude is None


def test_site_mentions_lubumbashi(client, catalog):
    html = client.get("/").content.decode()
    assert "Lubumbashi" in html and "Kinshasa" not in html


def test_time_zone_is_lubumbashi(settings):
    assert settings.TIME_ZONE == "Africa/Lubumbashi"
    assert Order._meta.get_field("delivery_latitude").null

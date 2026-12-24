import pytest

from apps.shipping.models import Address

pytestmark = pytest.mark.django_db

ADDRESSES = "/api/v1/shipping/addresses/"


def address_payload(zone, **overrides):
    data = {"full_name": "Awa Mbuyi", "phone": "+243812345678", "zone": zone.pk, "street": "Av. Kasa-Vubu 3"}
    data.update(overrides)
    return data


def test_zones_list_only_active_with_fees(api, shipping):
    data = api.get("/api/v1/shipping/zones/").data
    assert [z["name"] for z in data] == ["Kampemba", "Kenya"]
    assert data[0]["fee"] == {"amount": "5600.00", "currency": "CDF"}


def test_pickup_points(api, shipping):
    assert [p["name"] for p in api.get("/api/v1/shipping/pickup-points/").data] == ["Boutique DSJPO"]


def test_addresses_are_private(auth_api, shipping):
    from rest_framework.test import APIClient

    from apps.accounts.models import User

    other = User.objects.create_user(email="autre@example.com", password="x")
    theirs = Address.objects.create(user=other, full_name="X", phone="+243800000000", zone=shipping["kampemba"], street="Y")
    assert [a["id"] for a in auth_api.get(ADDRESSES).data] == [shipping["adresse"].pk]
    assert auth_api.get(f"{ADDRESSES}{theirs.pk}/").status_code == 404
    assert APIClient().get(ADDRESSES).status_code == 401


def test_first_address_becomes_default(auth_api, user, shipping):
    Address.objects.filter(user=user).delete()
    response = auth_api.post(ADDRESSES, address_payload(shipping["kenya"]))
    assert response.status_code == 201 and response.data["is_default"] is True


def test_new_default_address_replaces_previous_one(auth_api, user, shipping):
    response = auth_api.post(ADDRESSES, address_payload(shipping["kenya"], is_default=True))
    assert response.status_code == 201
    defaults = Address.objects.filter(user=user, is_default=True)
    assert list(defaults.values_list("pk", flat=True)) == [response.data["id"]]

    old = shipping["adresse"].pk
    auth_api.patch(f"{ADDRESSES}{old}/", {"is_default": True})
    assert list(Address.objects.filter(user=user, is_default=True).values_list("pk", flat=True)) == [old]


def test_inactive_zone_and_bad_phone_are_rejected(auth_api, shipping):
    assert auth_api.post(ADDRESSES, address_payload(shipping["fermee"])).status_code == 400
    assert auth_api.post(ADDRESSES, address_payload(shipping["kampemba"], phone="0812")).status_code == 400


@pytest.mark.parametrize("url", ["/admin/shipping/deliveryzone/", "/admin/shipping/pickuppoint/", "/admin/shipping/address/", "/admin/cart/cart/"])
def test_admin_pages_render(admin_client, shipping, url):
    assert admin_client.get(url).status_code == 200

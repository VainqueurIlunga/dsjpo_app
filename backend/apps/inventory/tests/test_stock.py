import pytest

from apps.inventory.models import StockMovement
from apps.inventory.services import InsufficientStock, adjust_stock

pytestmark = pytest.mark.django_db


def test_adjust_stock_records_movement(catalog, user):
    variant = catalog["robe_s_noir"]
    movement = adjust_stock(variant, 10, StockMovement.Reason.RESTOCK, user=user, reference="BL-001")
    variant.refresh_from_db()
    assert variant.stock == 15
    assert movement.stock_after == 15 and movement.created_by == user


def test_stock_cannot_go_negative(catalog):
    variant = catalog["robe_s_noir"]
    with pytest.raises(InsufficientStock):
        adjust_stock(variant, -6, StockMovement.Reason.SALE)
    variant.refresh_from_db()
    assert variant.stock == 5
    assert not StockMovement.objects.exists()


def test_admin_stock_movement(admin_client, catalog):
    variant = catalog["robe_m_noir"]
    response = admin_client.post(
        "/admin/inventory/stockmovement/add/",
        {"variant": variant.pk, "delta": 7, "reason": "restock", "reference": "", "note": ""},
    )
    assert response.status_code == 302
    variant.refresh_from_db()
    assert variant.stock == 7

    response = admin_client.post(
        "/admin/inventory/stockmovement/add/",
        {"variant": variant.pk, "delta": -50, "reason": "adjustment", "reference": "", "note": ""},
    )
    assert response.status_code == 200  # formulaire réaffiché avec l'erreur
    variant.refresh_from_db()
    assert variant.stock == 7


@pytest.mark.parametrize(
    "url",
    [
        "/admin/catalog/product/", "/admin/catalog/product/add/", "/admin/catalog/productvariant/",
        "/admin/catalog/size/", "/admin/catalog/color/", "/admin/inventory/stockmovement/",
        "/admin/inventory/stockmovement/add/", "/admin/currency/exchangerate/add/",
    ],
)
def test_admin_pages_render(admin_client, catalog, url):
    assert admin_client.get(url).status_code == 200


def test_admin_product_change_page(admin_client, catalog):
    assert admin_client.get(f"/admin/catalog/product/{catalog['robe'].pk}/change/").status_code == 200

from decimal import Decimal

import pytest

pytestmark = pytest.mark.django_db

URL = "/api/v1/catalog/products/"


def slugs(response):
    return [p["slug"] for p in response.data["results"]]


class TestProductList:
    def test_lists_only_sellable_products(self, api, catalog):
        response = api.get(URL)
        assert response.status_code == 200
        # Ni produit désactivé, ni produit sans variante.
        assert sorted(slugs(response)) == ["chemise-ose", "robe-audace"]

    def test_price_is_lowest_variant_price_in_cdf_by_default(self, api, catalog):
        robe = next(p for p in api.get(URL).data["results"] if p["slug"] == "robe-audace")
        assert robe["price"] == {"amount": "56000.00", "currency": "CDF"}
        assert robe["original_price"] is None
        assert robe["in_stock"] is True
        assert [c["name"] for c in robe["colors"]] == ["Bleu", "Noir"]

    def test_prices_converted_to_usd_on_request(self, api, catalog):
        robe = next(p for p in api.get(URL, {"currency": "usd"}).data["results"] if p["slug"] == "robe-audace")
        assert robe["price"] == {"amount": "20.00", "currency": "USD"}

    def test_unknown_currency_is_rejected(self, api, catalog):
        assert api.get(URL, {"currency": "EUR"}).status_code == 400

    def test_filter_by_parent_category_includes_subcategories(self, api, catalog):
        assert slugs(api.get(URL, {"category": "femme"})) == ["robe-audace"]

    def test_filter_by_hidden_or_unknown_category_returns_nothing(self, api, catalog):
        catalog["femme"].is_active = False
        catalog["femme"].save()
        assert slugs(api.get(URL, {"category": "robes"})) == []
        assert slugs(api.get(URL, {"category": "inconnue"})) == []

    def test_hidden_category_hides_its_products(self, api, catalog):
        catalog["femme"].is_active = False
        catalog["femme"].save()
        assert slugs(api.get(URL)) == ["chemise-ose"]

    def test_search_size_color_and_price_filters(self, api, catalog):
        assert slugs(api.get(URL, {"q": "audace"})) == ["robe-audace"]
        assert slugs(api.get(URL, {"size": catalog["s"].pk})) == ["robe-audace"]
        assert sorted(slugs(api.get(URL, {"color": catalog["bleu"].pk}))) == ["chemise-ose", "robe-audace"]
        assert slugs(api.get(URL, {"max_price": "30000"})) == ["chemise-ose"]
        assert slugs(api.get(URL, {"min_price": "30000"})) == ["robe-audace"]
        assert slugs(api.get(URL, {"featured": "true"})) == ["robe-audace"]

    def test_in_stock_filter(self, api, catalog):
        catalog["chemise_m"].stock = 0
        catalog["chemise_m"].save()
        assert slugs(api.get(URL, {"in_stock": "true"})) == ["robe-audace"]

    def test_ordering_by_price(self, api, catalog):
        assert slugs(api.get(URL, {"ordering": "price"})) == ["chemise-ose", "robe-audace"]
        assert slugs(api.get(URL, {"ordering": "-price"})) == ["robe-audace", "chemise-ose"]

    def test_size_filter_does_not_distort_prices(self, api, catalog):
        robe = api.get(URL, {"size": catalog["s"].pk}).data["results"][0]
        assert robe["price"]["amount"] == "56000.00"

    def test_invalid_filter_is_rejected(self, api, catalog):
        assert api.get(URL, {"ordering": "hasard"}).status_code == 400


class TestProductDetail:
    def test_detail_lists_variants_sizes_and_breadcrumb(self, api, catalog):
        response = api.get(f"{URL}robe-audace/")
        assert response.status_code == 200
        data = response.data
        assert [c["slug"] for c in data["breadcrumb"]] == ["femme", "robes"]
        assert [s["name"] for s in data["sizes"]] == ["S", "M"]
        variants = {v["sku"]: v for v in data["variants"]}
        assert variants["ROBE-AUDACE-S-BLEU"]["price"]["amount"] == "61600.00"
        assert variants["ROBE-AUDACE-M-NOIR"]["in_stock"] is False
        assert "stock" not in variants["ROBE-AUDACE-S-NOIR"]  # la quantité exacte reste interne

    def test_inactive_variant_is_hidden(self, api, catalog):
        catalog["robe_s_bleu"].is_active = False
        catalog["robe_s_bleu"].save()
        skus = [v["sku"] for v in api.get(f"{URL}robe-audace/").data["variants"]]
        assert "ROBE-AUDACE-S-BLEU" not in skus

    def test_inactive_product_is_not_found(self, api, catalog):
        assert api.get(f"{URL}prototype/").status_code == 404

    def test_catalog_is_read_only(self, staff_api, catalog):
        assert staff_api.post(URL, {"name": "x"}).status_code == 405


def test_sizes_and_colors_endpoints(api, catalog):
    assert [s["name"] for s in api.get("/api/v1/catalog/sizes/").data] == ["S", "M"]
    assert {c["hex_code"] for c in api.get("/api/v1/catalog/colors/").data} == {"#000000", "#1240A0"}


def test_variant_sku_and_unique_combination(catalog):
    from django.db import IntegrityError, transaction

    from apps.catalog.models import ProductVariant

    assert catalog["robe_s_noir"].sku == "ROBE-AUDACE-S-NOIR"
    with pytest.raises(IntegrityError), transaction.atomic():
        ProductVariant.objects.create(product=catalog["robe"], size=catalog["s"], color=catalog["noir"])
    assert catalog["robe_m_noir"].unit_price == Decimal("56000")

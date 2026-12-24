"""Vitrine 3D : API `catalog/showcase/`, page « La vitrine » et ajout rapide au panier."""

import io
from decimal import Decimal

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from PIL import Image

from apps.cart.models import CartItem
from apps.catalog.models import Look, Product, ProductImage

pytestmark = pytest.mark.django_db
URL = "/api/v1/catalog/showcase/"


def png(name="piece.png"):
    buffer = io.BytesIO()
    Image.new("RGBA", (4, 4), (0, 0, 0, 0)).save(buffer, "PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


def add_image(product, kind, color=None, position=0):
    return ProductImage.objects.create(product=product, image=png(), kind=kind, color=color, position=position)


@pytest.fixture
def scene(catalog):
    robe, chemise = catalog["robe"], catalog["chemise"]
    robe.showcase = Product.Showcase.RACK
    robe.save()
    chemise.showcase = Product.Showcase.FLOATING
    chemise.save()
    add_image(robe, ProductImage.Kind.PHOTO, position=0)
    add_image(robe, ProductImage.Kind.FRONT, catalog["noir"], position=1)
    add_image(robe, ProductImage.Kind.BACK, catalog["noir"], position=2)
    add_image(robe, ProductImage.Kind.FRONT, catalog["bleu"], position=3)
    add_image(chemise, ProductImage.Kind.FRONT, position=0)
    look = Look.objects.create(name="Audace du soir", image=png("look.png"))
    look.products.add(robe, catalog["cachee"])
    return {**catalog, "look": look}


class TestShowcaseApi:
    def test_scenes_with_cutouts_and_prices(self, api, scene):
        data = api.get(URL).json()
        assert [p["name"] for p in data["rack"]] == ["Robe Audace"]
        assert [p["name"] for p in data["floating"]] == ["Chemise Ose"]
        robe = data["rack"][0]
        assert robe["price"] == {"amount": "56000.00", "currency": "CDF"}
        views = {v["color"]["name"]: v for v in robe["views"]}
        assert views["Noir"]["front"].endswith(".png") and views["Noir"]["back"].endswith(".png")
        assert views["Bleu"]["back"] is None  # pas de dos pour ce coloris : balancement seulement
        # Une vue sans couleur vaut pour toutes les couleurs.
        assert data["floating"][0]["views"][0]["color"] is None

    def test_back_view_is_never_the_thumbnail(self, api, scene):
        robe = scene["robe"]
        ProductImage.objects.filter(product=robe).exclude(kind=ProductImage.Kind.BACK).delete()
        listed = api.get("/api/v1/catalog/products/", {"q": "Robe"}).json()["results"][0]
        assert listed["image"] is None

    def test_product_without_front_cutout_is_left_out(self, api, scene):
        ProductImage.objects.filter(product=scene["chemise"]).delete()
        assert api.get(URL).json()["floating"] == []

    def test_looks_list_only_pieces_on_sale(self, api, scene):
        look = api.get(URL).json()["looks"][0]
        assert look["name"] == "Audace du soir" and look["image"].endswith(".png")
        assert [p["name"] for p in look["products"]] == ["Robe Audace"]  # le prototype masqué n'apparaît pas

    def test_hidden_look_and_usd_prices(self, api, scene):
        Look.objects.update(is_active=False)
        data = api.get(URL, {"currency": "USD"}).json()
        assert data["looks"] == []
        assert data["rack"][0]["price"] == {"amount": "20.00", "currency": "USD"}


class TestVitrinePage:
    def test_page_lists_scenes(self, client, scene):
        html = client.get("/vitrine/").content.decode()
        assert "Le portant" in html and "En apesanteur" in html and "Audace du soir" in html
        assert 'id="showcase-data"' in html

    def test_empty_page(self, client, catalog):
        assert "La vitrine se prépare" in client.get("/vitrine/").content.decode()


class TestQuickAdd:
    def test_requires_login(self, client, scene):
        response = client.post("/panier/ajout-rapide/", {"variant": scene["robe_s_noir"].pk, "next": "/vitrine/#portant"})
        assert response.status_code == 401
        assert response.json()["login"].startswith("/connexion/?next=/vitrine/")

    def test_adds_and_returns_cart_count(self, user, scene):
        web = Client()
        web.force_login(user)
        response = web.post("/panier/ajout-rapide/", {"variant": scene["robe_s_noir"].pk, "quantity": 2})
        assert response.status_code == 200 and response.json() == {"count": 2}
        assert CartItem.objects.get(cart__user=user).quantity == 2

    def test_out_of_stock_is_refused(self, user, scene):
        web = Client()
        web.force_login(user)
        response = web.post("/panier/ajout-rapide/", {"variant": scene["robe_m_noir"].pk})
        assert response.status_code == 400 and response.json()["error"]
        assert web.post("/panier/ajout-rapide/", {"variant": "abc"}).status_code == 400


class TestColourViews:
    """Chaque coloris vendu a sa vue 3D : sa photo, ou un aperçu teinté d'un coloris clair."""

    def test_missing_colours_are_tinted_from_a_light_base(self, api, catalog):
        from apps.catalog.models import Color, ProductVariant

        robe = catalog["robe"]
        ecru = Color.objects.create(name="Écru", hex_code="#EFE8D8")
        ProductVariant.objects.create(product=robe, size=catalog["s"], color=ecru, stock=3)
        add_image(robe, ProductImage.Kind.FRONT, ecru)
        views = {v["color"]["name"]: v for v in api.get("/api/v1/catalog/products/robe-audace/").json()["views"]}
        assert set(views) == {"Écru", "Noir", "Bleu"}
        assert views["Écru"]["tint"] is None
        assert views["Noir"]["tint"] == "#000000" and views["Bleu"]["tint"] == "#1240A0"
        assert views["Noir"]["front"] == views["Écru"]["front"]  # même photo, teintée

    def test_dark_photo_is_never_used_as_a_tint_base(self, api, scene):
        ProductImage.objects.filter(product=scene["robe"], color=scene["bleu"]).delete()
        views = api.get("/api/v1/catalog/products/robe-audace/").json()["views"]
        assert [(v["color"]["name"], v["tint"]) for v in views] == [("Noir", None)]

    def test_no_cutout_means_no_views(self, api, catalog):
        assert api.get("/api/v1/catalog/products/robe-audace/").json()["views"] == []

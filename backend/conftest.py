import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User

PASSWORD = "Osez-DSJPO-2026"


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture
def user(db):
    return User.objects.create_user(
        email="awa@example.com", password=PASSWORD, first_name="Awa", last_name="Mbuyi"
    )


@pytest.fixture
def auth_api(api, user):
    response = api.post("/api/v1/auth/token/", {"email": user.email, "password": PASSWORD})
    api.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")
    api.refresh_token = response.data["refresh"]
    return api


@pytest.fixture
def staff_api(api, db):
    staff = User.objects.create_user(email="equipe@dsjpo.com", password=PASSWORD, is_staff=True)
    api.force_authenticate(staff)
    return api


@pytest.fixture
def catalog(db):
    """Petit catalogue de référence partagé par les tests (prix en CDF)."""
    from decimal import Decimal

    from apps.catalog.models import Category, Color, Product, ProductVariant, Size
    from apps.currency.models import ExchangeRate

    ExchangeRate.objects.create(cdf_per_usd=Decimal("2800"))
    femme = Category.objects.create(name="Femme", position=1)
    robes = Category.objects.create(name="Robes", parent=femme)
    homme = Category.objects.create(name="Homme", position=2)
    s, m = Size.objects.create(name="S", position=1), Size.objects.create(name="M", position=2)
    noir = Color.objects.create(name="Noir", hex_code="#000000")
    bleu = Color.objects.create(name="Bleu", hex_code="#1240A0")

    robe = Product.objects.create(name="Robe Audace", category=robes, base_price=Decimal("56000"), is_featured=True)
    robe_s_noir = ProductVariant.objects.create(product=robe, size=s, color=noir, stock=5)
    robe_m_noir = ProductVariant.objects.create(product=robe, size=m, color=noir, stock=0)
    robe_s_bleu = ProductVariant.objects.create(product=robe, size=s, color=bleu, stock=2, price=Decimal("61600"))

    chemise = Product.objects.create(name="Chemise Ose", category=homme, base_price=Decimal("28000"))
    chemise_m = ProductVariant.objects.create(product=chemise, size=m, color=bleu, stock=10)

    cachee = Product.objects.create(name="Prototype", category=homme, base_price=Decimal("1000"), is_active=False)
    ProductVariant.objects.create(product=cachee, stock=3)
    sans_variante = Product.objects.create(name="Sans variante", category=homme, base_price=Decimal("1000"))

    return {k: v for k, v in locals().items() if k != "Decimal"}


@pytest.fixture
def shipping(db, user):
    from decimal import Decimal

    from apps.shipping.models import Address, DeliveryZone, PickupPoint

    kampemba = DeliveryZone.objects.create(city="Lubumbashi", name="Kampemba", fee=Decimal("5600"))
    kenya = DeliveryZone.objects.create(city="Lubumbashi", name="Kenya", fee=Decimal("8400"))
    fermee = DeliveryZone.objects.create(city="Lubumbashi", name="Annexe", fee=Decimal("20000"), is_active=False)
    boutique = PickupPoint.objects.create(name="Boutique DSJPO", city="Lubumbashi", address="Av. du Commerce 12")
    adresse = Address.objects.create(
        user=user, full_name="Awa Mbuyi", phone="+243812345678", zone=kampemba,
        street="Av. de la Justice 25", landmark="Face à la pharmacie", is_default=True,
    )
    return {k: v for k, v in locals().items() if k not in ("Decimal", "db", "user")}

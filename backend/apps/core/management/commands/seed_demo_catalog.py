"""Catalogue de démonstration avec photos, pour simuler la boutique (développement uniquement).

Relançable : ne crée que ce qui manque et n'écrase rien.
"""

from datetime import timedelta
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.core.files import File
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.catalog.models import Category, Color, Product, ProductImage, ProductVariant, Size
from apps.currency.models import ExchangeRate
from apps.inventory.models import StockMovement
from apps.inventory.services import adjust_stock
from apps.payments.models import ManualPaymentAccount
from apps.promotions.models import CatalogPromotion, Coupon
from apps.shipping.models import DeliveryZone, PickupPoint

PHOTOS = Path(settings.BASE_DIR) / "demo_assets" / "products"

COLORS = {
    "Noir": "#111111", "Blanc": "#FFFFFF", "Bleu DSJPO": "#1240A0", "Orange": "#F7931E",
    "Rouge": "#C8102E", "Bordeaux": "#6D1A36", "Vert wax": "#1F7A4C", "Wax multicolore": "#D98E04",
    "Bleu nuit": "#1B2A5C", "Beige": "#E6D8C3", "Gris": "#8A8D91", "Rose poudré": "#E8A6A8",
    "Marron": "#7B4A2A", "Floral bleu": "#3C6FB4",
}
CLOTHES = ["XS", "S", "M", "L", "XL"]
SHOES_W = ["37", "38", "39", "40", "41"]
SHOES_M = ["40", "41", "42", "43", "44", "45"]

# (catégorie, sous-catégorie)
TREE = {
    "Femme": ["Robes", "Pagnes & Wax", "Hauts", "Chaussures femme"],
    "Homme": ["Chemises", "Costumes & vestes", "Chaussures homme"],
    "Accessoires": ["Sacs", "Montres"],
}

# nom, sous-catégorie, prix CDF, tailles, {couleur: [photos]}, mis en avant, description
PRODUCTS = [
    ("Robe Soirée Éclat", "Robes", 245000, CLOTHES[1:4], {"Bordeaux": ["robe-bordeaux"]}, True,
     "Tulle brodé et silhouette fluide : la robe des grandes soirées, pour une entrée remarquée."),
    ("Robe Fourreau Passion", "Robes", 135000, CLOTHES, {"Rouge": ["robe-rouge"]}, False,
     "Un rouge franc et une coupe ajustée qui affirment votre présence, du bureau au dîner."),
    ("Ensemble Wax Liberté", "Pagnes & Wax", 98000, CLOTHES[1:], {"Vert wax": ["wax-vert", "wax-jaune"]}, True,
     "Ensemble en wax 100 % coton, foulard assorti. Nos racines, notre fierté, votre style."),
    ("Ensemble Wax Fierté", "Pagnes & Wax", 89000, CLOTHES[1:4], {"Wax multicolore": ["wax-fleurs"]}, False,
     "Top croisé et jupe portefeuille en wax : un duo lumineux pour toutes les célébrations."),
    ("Robe Wax Horizon", "Pagnes & Wax", 112000, CLOTHES[:4], {"Bleu nuit": ["wax-bleu"]}, False,
     "Robe longue bustier en wax aux motifs graphiques, avec une traîne légère."),
    ("Blouse Confiance", "Hauts", 42000, CLOTHES, {"Rouge": ["blouse-rouge"]}, False,
     "Col fendu et tombé souple : la blouse qui donne de l'assurance dès le matin."),
    ("Chemisier Lumière", "Hauts", 45000, CLOTHES, {"Blanc": ["chemise-femme-blanche"]}, False,
     "Chemisier ample en voile de coton, boutons nacrés. L'essentiel élégant."),
    ("Top Essentiel", "Hauts", 25000, CLOTHES, {"Noir": ["top-noir"]}, False,
     "Le top sans manches qui va avec tout. Simple, net, indispensable."),
    ("Escarpins Élégance", "Chaussures femme", 76000, SHOES_W, {"Beige": ["escarpins-blancs"]}, True,
     "Escarpins à bout pointu en cuir texturé, talon 9 cm. Pour marcher droit vers vos objectifs."),
    ("Escarpins Floraux", "Chaussures femme", 82000, SHOES_W, {"Floral bleu": ["escarpins-fleurs"]}, False,
     "Imprimé floral audacieux et talon aiguille : la touche qui fait la différence."),
    ("Chemise Carreaux Ambition", "Chemises", 39000, CLOTHES[1:], {"Gris": ["chemise-carreaux"]}, False,
     "Flanelle douce à carreaux, poches à rabat. Décontractée, jamais négligée."),
    ("Costume Réussite", "Costumes & vestes", 320000, CLOTHES[1:], {"Bleu DSJPO": ["costume-bleu"]}, True,
     "Costume deux pièces coupe ajustée, dans le bleu signature DSJPO. Le costume des grands jours."),
    ("Veste Leader", "Costumes & vestes", 185000, CLOTHES[1:], {"Noir": ["veste-noire"]}, False,
     "Blazer noir structuré, revers fins. À porter sur une chemise comme sur un t-shirt."),
    ("Richelieu Prestige", "Chaussures homme", 140000, SHOES_M, {"Marron": ["richelieu-marron"]}, False,
     "Richelieu en cuir pleine fleur, semelle cousue. Le classique qui ne se démode pas."),
    ("Derby Assurance", "Chaussures homme", 125000, SHOES_M, {"Noir": ["derby-noir"]}, False,
     "Derby en cuir noir brillant, confortables du matin au soir."),
    ("Cartable Entrepreneur", "Sacs", 115000, [None], {"Gris": ["sac-gris"]}, True,
     "Cartable en cuir grainé, boucles dorées et bandoulière amovible. Pour celles et ceux qui bâtissent."),
    ("Sac Douceur", "Sacs", 68000, [None], {"Rose poudré": ["sac-rose"]}, False,
     "Sac à main matelassé rose poudré, fermoir goutte doré."),
    ("Montre Détermination", "Montres", 95000, [None], {"Marron": ["montre-cuir"]}, False,
     "Cadran épuré et bracelet en cuir : chaque minute compte quand on ose."),
    ("Montre Connectée Élan", "Montres", 150000, [None], {"Blanc": ["montre-blanche"]}, False,
     "Montre connectée minimaliste : notifications, pas, sommeil. Bracelet silicone blanc."),
]

# Photos ajoutées aux produits du premier jeu de démonstration (seed_demo).
EXISTING_PHOTOS = {
    "robe-audace": {"Noir": ["robe-noire"]},
    "chemise-ose": {"Blanc": ["chemise-blanche"], "Bleu DSJPO": ["chemise-bleue"]},
    "sac-independance": {"Orange": ["sac-marron"]},
}

# Quelques variantes presque épuisées ou épuisées, pour tester les alertes de stock.
SCARCE = {("Robe Soirée Éclat", "S"): 1, ("Robe Soirée Éclat", "L"): 0, ("Escarpins Élégance", "41"): 0,
          ("Costume Réussite", "XL"): 2, ("Ensemble Wax Liberté", "M"): 2}


class Command(BaseCommand):
    help = "Ajoute un catalogue de démonstration avec photos (développement uniquement)."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Réservé au développement (DEBUG=True).")
        if not PHOTOS.exists():
            raise CommandError(f"Dossier de photos introuvable : {PHOTOS}")
        with transaction.atomic():
            created = self._seed()
        self.stdout.write(self.style.SUCCESS(
            f"{created} produit(s) ajouté(s). Catalogue : {Product.objects.filter(is_active=True).count()} produits, "
            f"{ProductImage.objects.count()} photos, {ProductVariant.objects.count()} variantes."
        ))

    def _seed(self):
        if not ExchangeRate.objects.exists():
            ExchangeRate.objects.create(cdf_per_usd=Decimal("2800"), note="Taux de démonstration")
        colors = {name: Color.objects.get_or_create(name=name, defaults={"hex_code": hex_})[0] for name, hex_ in COLORS.items()}
        sizes = {}
        for i, name in enumerate(CLOTHES + sorted(set(SHOES_W + SHOES_M), key=int)):
            sizes[name] = Size.objects.get_or_create(name=name, defaults={"position": i})[0]

        categories = {}
        for position, (root_name, children) in enumerate(TREE.items()):
            root = Category.objects.filter(name=root_name, parent=None).first() or Category.objects.create(name=root_name, position=position)
            for child_position, child_name in enumerate(children):
                child = Category.objects.filter(name=child_name, parent=root).first()
                categories[child_name] = child or Category.objects.create(name=child_name, parent=root, position=child_position)

        created = 0
        for name, sub, price, size_names, photos, featured, description in PRODUCTS:
            product, is_new = Product.objects.get_or_create(
                name=name,
                defaults={"category": categories[sub], "base_price": Decimal(price), "is_featured": featured, "description": description},
            )
            if not is_new:
                continue
            created += 1
            for color_name in photos:
                for size_name in size_names:
                    variant = ProductVariant.objects.create(
                        product=product, color=colors[color_name], size=sizes.get(size_name) if size_name else None,
                    )
                    stock = SCARCE.get((name, size_name), 4 + (len(name) + len(size_name or "")) % 9)
                    if stock:
                        adjust_stock(variant, stock, StockMovement.Reason.RESTOCK, note="Stock de démonstration")
            self._attach_photos(product, photos, colors)

        for slug, photos in EXISTING_PHOTOS.items():
            product = Product.objects.filter(slug=slug).first()
            if product and not product.images.exists():
                self._attach_photos(product, photos, colors)

        promo, promo_new = CatalogPromotion.objects.get_or_create(
            name="Semaine de l'audace",
            defaults={"percent_off": Decimal("20"), "ends_at": timezone.now() + timedelta(days=14)},
        )
        if promo_new:
            promo.categories.add(categories["Sacs"])
            promo.products.add(*Product.objects.filter(name__in=["Robe Fourreau Passion", "Blouse Confiance"]))
        Coupon.objects.get_or_create(
            code="OSEZ10",
            defaults={"description": "10 % sur votre commande", "discount_type": "percent", "value": Decimal("10"),
                      "max_discount_cdf": Decimal("30000"), "min_subtotal_cdf": Decimal("50000"), "usage_limit_per_user": 1},
        )
        if not DeliveryZone.objects.exists():
            for i, (zone, fee) in enumerate([("Lubumbashi", 5000), ("Kampemba", 6000), ("Kamalondo", 5000), ("Kenya", 6000), ("Katuba", 7000), ("Rwashi", 7000), ("Annexe", 9000)]):
                DeliveryZone.objects.create(city="Lubumbashi", name=zone, fee=Decimal(fee), position=i)
        if not ManualPaymentAccount.objects.exists():
            # Numéros FICTIFS : à remplacer par les vrais numéros DSJPO dans l'administration.
            for i, (operator, number) in enumerate([("mpesa", "+243810000001"), ("airtel", "+243990000002"), ("orange", "+243890000003")]):
                ManualPaymentAccount.objects.create(operator=operator, number=number, account_name="DSJPO (DÉMO)", position=i)
        if not PickupPoint.objects.exists():
            PickupPoint.objects.create(name="Boutique DSJPO", city="Lubumbashi", address="Adresse de démonstration")
        return created

    @staticmethod
    def _attach_photos(product, photos, colors):
        position = 0
        for color_name, files in photos.items():
            for stem in files:
                with open(PHOTOS / f"{stem}.jpg", "rb") as fh:
                    image = ProductImage(product=product, color=colors.get(color_name), position=position, alt_text=product.name)
                    image.image.save(f"{product.slug}-{position + 1}.jpg", File(fh), save=True)
                position += 1

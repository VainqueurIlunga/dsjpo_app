"""Vitrine 3D de démonstration avec les photos DSJPO détourées (développement uniquement).

Crée la Casquette, le T-shirt et le Sweat à capuche Signature, un PNG détouré par coloris,
et le look « Signature noir ». Relançable : ne crée que ce qui manque.
Les prix sont provisoires : à corriger dans l'administration.
"""

from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.core.files import File
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.catalog.models import Category, Color, Look, Product, ProductImage, ProductVariant, Size
from apps.inventory.models import StockMovement
from apps.inventory.services import adjust_stock

ASSETS = Path(settings.BASE_DIR) / "demo_assets" / "vitrine"

COLORS = {
    "Orange": "#F7931E", "Bleu nuit": "#1B2A5C", "Bleu DSJPO": "#1240A0", "Vert olive": "#4B5320",
    "Gris": "#8A8D91", "Rose poudré": "#E8A6A8", "Jaune soleil": "#F2C200", "Bleu ciel": "#8EC5F0",
    "Noir": "#111111", "Rouge": "#C8102E", "Marron": "#7B4A2A", "Écru": "#EFE8D8",
}
SIZES = ["S", "M", "L", "XL"]

# nom, (univers, sous-catégorie), prix CDF, tailles, présentation, mis en avant, coloris vendus,
# {couleur: fichier détouré}, photos, description. Un coloris sans fichier détouré est en vente mais
# n'apparaît pas dans la vitrine (photo séparée sur fond uni nécessaire).
PRODUCTS = [
    ("Casquette Signature", ("Accessoires", "Casquettes"), 25000, [None], Product.Showcase.FLOATING, True, None, {
        "Orange": "casquette-orange", "Bleu nuit": "casquette-bleu-nuit", "Bleu DSJPO": "casquette-bleu-dsjpo",
        "Vert olive": "casquette-vert-olive", "Gris": "casquette-gris", "Rose poudré": "casquette-rose",
        "Jaune soleil": "casquette-jaune", "Bleu ciel": "casquette-bleu-ciel",
    }, [], "Casquette six panneaux brodée du monogramme DSJPO. Visière incurvée, réglable à l'arrière. Huit coloris pour oser chaque jour."),
    ("T-shirt Signature", ("Homme", "T-shirts & sweats"), 35000, SIZES, Product.Showcase.RACK, False,
     ["Noir", "Écru", "Bleu ciel", "Rose poudré", "Rouge", "Marron", "Orange"],
     {"Noir": "tshirt-noir", "Écru": "tshirt-ecru"}, ["tshirts-corde.jpg"], "T-shirt en coton épais, coupe droite, monogramme DSJPO brodé sur le cœur. L'essentiel qui affirme."),
    ("Sweat à capuche Signature", ("Homme", "T-shirts & sweats"), 65000, SIZES, Product.Showcase.RACK, True, None, {
        "Noir": "sweat-noir",
    }, ["sweat-porte.jpg"], "Sweat à capuche molletonné, poche kangourou, monogramme DSJPO brodé. Chaud, net, assuré."),
]
LOOK = ("Signature noir", "look-signature-noir", ["Sweat à capuche Signature", "Casquette Signature"])


class Command(BaseCommand):
    help = "Ajoute la vitrine 3D de démonstration (photos DSJPO détourées). Développement uniquement."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Réservé au développement (DEBUG=True).")
        if not ASSETS.exists():
            raise CommandError(f"Dossier introuvable : {ASSETS}")
        with transaction.atomic():
            created = self._seed()
        self.stdout.write(self.style.SUCCESS(f"Vitrine : {created} produit(s) ajouté(s), {Look.objects.count()} look(s)."))

    def _seed(self):
        colors = {name: Color.objects.get_or_create(name=name, defaults={"hex_code": hex_})[0] for name, hex_ in COLORS.items()}
        sizes = {}
        for name in SIZES:
            sizes[name] = Size.objects.filter(name=name).first() or Size.objects.create(name=name, position=len(sizes) + 1)

        created = 0
        for name, (root_name, sub_name), price, size_names, showcase, featured, sold, cutouts, photos, description in PRODUCTS:
            root = Category.objects.filter(name=root_name, parent=None).first() or Category.objects.create(name=root_name)
            sub = Category.objects.filter(name=sub_name, parent=root).first() or Category.objects.create(name=sub_name, parent=root)
            product, is_new = Product.objects.get_or_create(
                name=name,
                defaults={"category": sub, "base_price": Decimal(price), "is_featured": featured,
                          "description": description, "showcase": showcase},
            )
            if not is_new:
                continue
            created += 1
            for i, color_name in enumerate(sold or cutouts):
                for size_name in size_names:
                    variant = ProductVariant.objects.create(product=product, color=colors[color_name], size=sizes.get(size_name))
                    adjust_stock(variant, 3 + (i * 3 + len(size_name or "")) % 8, StockMovement.Reason.RESTOCK, note="Stock de démonstration")
            position = 0
            for color_name, stem in cutouts.items():
                self._image(product, f"{stem}.png", ProductImage.Kind.FRONT, colors[color_name], position)
                position += 1
            for filename in photos:
                self._image(product, filename, ProductImage.Kind.PHOTO, None, position)
                position += 1

        look_name, stem, pieces = LOOK
        if not Look.objects.filter(name=look_name).exists():
            look = Look(name=look_name)
            with open(ASSETS / f"{stem}.png", "rb") as fh:
                look.image.save(f"{stem}.png", File(fh), save=True)
            look.products.set(Product.objects.filter(name__in=pieces))
        return created

    @staticmethod
    def _image(product, filename, kind, color, position):
        with open(ASSETS / filename, "rb") as fh:
            image = ProductImage(product=product, kind=kind, color=color, position=position, alt_text=product.name)
            image.image.save(f"{product.slug}-{position + 1}{Path(filename).suffix}", File(fh), save=True)

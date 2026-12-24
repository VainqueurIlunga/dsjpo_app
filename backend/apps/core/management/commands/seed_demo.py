from decimal import Decimal

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.catalog.models import Category, Color, Product, ProductVariant, Size
from apps.currency.models import ExchangeRate
from apps.inventory.models import StockMovement
from apps.inventory.services import adjust_stock
from apps.shipping.models import DeliveryZone, PickupPoint


class Command(BaseCommand):
    help = "Crée un petit catalogue de démonstration (développement uniquement)."

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Réservé au développement (DEBUG=True).")
        if Product.objects.exists():
            raise CommandError("Le catalogue contient déjà des produits : rien n'a été créé.")

        ExchangeRate.objects.create(cdf_per_usd=Decimal("2800"), note="Taux de démonstration")
        sizes = {n: Size.objects.get_or_create(name=n, defaults={"position": i})[0] for i, n in enumerate(["S", "M", "L", "XL"])}
        colors = {
            n: Color.objects.get_or_create(name=n, defaults={"hex_code": h})[0]
            for n, h in [("Noir", "#111111"), ("Bleu DSJPO", "#1240A0"), ("Orange", "#F7931E"), ("Blanc", "#FFFFFF")]
        }
        femme = Category.objects.create(name="Femme", position=1)
        homme = Category.objects.create(name="Homme", position=2)
        accessoires = Category.objects.create(name="Accessoires", position=3)
        robes = Category.objects.create(name="Robes", parent=femme)
        chemises = Category.objects.create(name="Chemises", parent=homme)
        sacs = Category.objects.create(name="Sacs", parent=accessoires)

        catalog = [
            ("Robe Audace", robes, "56000", ["S", "M", "L"], ["Noir", "Bleu DSJPO"], True),
            ("Chemise Ose", chemises, "28000", ["M", "L", "XL"], ["Blanc", "Bleu DSJPO"], False),
            ("Sac Indépendance", sacs, "84000", [None], ["Noir", "Orange"], True),
        ]
        for name, category, price, size_names, color_names, featured in catalog:
            product = Product.objects.create(
                name=name, category=category, base_price=Decimal(price), is_featured=featured,
                description=f"{name} — pièce de démonstration DSJPO.",
            )
            for size_name in size_names:
                for color_name in color_names:
                    variant = ProductVariant.objects.create(
                        product=product, size=sizes.get(size_name), color=colors[color_name]
                    )
                    adjust_stock(variant, 5, StockMovement.Reason.RESTOCK, note="Stock de démonstration")

        for i, (zone, fee) in enumerate([("Lubumbashi", 5000), ("Kampemba", 6000), ("Kamalondo", 5000), ("Kenya", 6000), ("Katuba", 7000), ("Rwashi", 7000), ("Annexe", 9000)]):
            DeliveryZone.objects.create(city="Lubumbashi", name=zone, fee=Decimal(fee), position=i)
        PickupPoint.objects.create(name="Boutique DSJPO", city="Lubumbashi", address="Adresse de démonstration", opening_hours="Lun–Sam 9h–18h")

        self.stdout.write(self.style.SUCCESS(
            f"{Product.objects.count()} produits, {ProductVariant.objects.count()} variantes, "
            f"{DeliveryZone.objects.count()} zones de livraison créés."
        ))

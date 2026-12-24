"""Vitrine 3D : looks, portant et pièces en apesanteur.

Partagé par l'API (`GET /api/v1/catalog/showcase/`) et la page « La vitrine » du site.
Seules les pièces réellement en vente apparaissent, avec les prix calculés par le serveur.
"""

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from .models import Look, Product, ProductImage
from .product_serializers import ColorSerializer, ProductListSerializer, absolute_url
from .queries import sellable_products


class ShowcaseViewSerializer(serializers.Serializer):
    color = ColorSerializer(allow_null=True, help_text="Couleur montrée ; null = toutes les couleurs.")
    front = serializers.URLField(help_text="Photo détourée de face (PNG transparent).")
    back = serializers.URLField(allow_null=True, help_text="Photo détourée de dos : permet le demi-tour complet.")
    tint = serializers.CharField(
        allow_null=True,
        help_text="Aperçu : pas encore de photo de ce coloris. Afficher la photo d'un coloris clair teintée de "
        "cette couleur (#RRGGBB) et le signaler au client (« Aperçu du coloris »).",
    )


class ShowcaseProductSerializer(ProductListSerializer):
    views = serializers.SerializerMethodField()

    class Meta(ProductListSerializer.Meta):
        fields = ProductListSerializer.Meta.fields + ["showcase", "views"]

    @extend_schema_field(ShowcaseViewSerializer(many=True))
    def get_views(self, product):
        return product_views(product, self.context.get("request"))


# Un coloris clair (écru, blanc…) peut servir de base pour prévisualiser les autres coloris.
TINT_BASE_MIN_LUMINANCE = 0.72


def luminance(hex_code):
    r, g, b = (int(hex_code[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def product_views(product, request=None):
    """Une vue 3D par coloris vendu.

    - coloris photographié (« détourée — face ») : sa photo, et son dos s'il existe ;
    - coloris sans photo : si un coloris clair est photographié, sa photo teintée (`tint`) ;
    - sinon le coloris n'a pas de vue (il reste en vente, sans présentation 3D).
    """
    fronts, backs = {}, {}
    for image in product.images.all():
        target = fronts if image.kind == ProductImage.Kind.FRONT else backs if image.kind == ProductImage.Kind.BACK else None
        if target is not None:
            target.setdefault(image.color_id, image)
    if not fronts:
        return []

    def view(front, color, tint=None):
        back = backs.get(front.color_id) or backs.get(None)
        return {
            "color": ColorSerializer(color).data if color else None,
            "front": absolute_url(request, front.image.url),
            "back": absolute_url(request, back.image.url) if back else None,
            "tint": tint,
        }

    views = [view(front, front.color) for front in fronts.values()]
    sold = {v.color.pk: v.color for v in getattr(product, "active_variants", []) if v.color is not None}
    missing = sorted((c for pk, c in sold.items() if pk not in fronts), key=lambda c: (c.position, c.name))
    bases = [f for f in fronts.values() if f.color is not None and luminance(f.color.hex_code) >= TINT_BASE_MIN_LUMINANCE]
    if missing and bases and None not in fronts:
        base = max(bases, key=lambda f: luminance(f.color.hex_code))
        views += [view(base, color, tint=color.hex_code.upper()) for color in missing]
    # Ordre des coloris du catalogue, pour que vignettes et pastilles se correspondent.
    order = {pk: (c.position, c.name) for pk, c in sold.items()}
    views.sort(key=lambda v: order.get(v["color"]["id"], (999, "")) if v["color"] else (-1, ""))
    return views


class LookSerializer(serializers.ModelSerializer):
    image = serializers.SerializerMethodField()
    products = serializers.SerializerMethodField()

    class Meta:
        model = Look
        fields = ["id", "name", "image", "products"]

    def get_image(self, look) -> str:
        return absolute_url(self.context.get("request"), look.image.url)

    @extend_schema_field(ShowcaseProductSerializer(many=True))
    def get_products(self, look):
        return [self.context["showcase_products"][pk] for pk in look.product_ids if pk in self.context["showcase_products"]]


class ShowcaseSerializer(serializers.Serializer):
    looks = LookSerializer(many=True)
    rack = ShowcaseProductSerializer(many=True, help_text="Vêtements du portant.")
    floating = ShowcaseProductSerializer(many=True, help_text="Pièces en apesanteur (accessoires, chaussures).")


def showcase_data(tree, context):
    """Données sérialisées de la vitrine (mêmes pour l'app et le site)."""
    looks = list(Look.objects.filter(is_active=True).prefetch_related("products"))
    for look in looks:
        look.product_ids = [p.pk for p in sorted(look.products.all(), key=lambda p: p.name)]
    ids = set(Product.objects.exclude(showcase=Product.Showcase.NONE).values_list("pk", flat=True))
    ids.update(pk for look in looks for pk in look.product_ids)
    products = list(sellable_products(tree).filter(pk__in=ids).order_by("-is_featured", "-created_at", "-id"))
    serialized = {p.pk: ShowcaseProductSerializer(p, context=context).data for p in products}

    def scene(kind):
        return [serialized[p.pk] for p in products if p.showcase == kind and serialized[p.pk]["views"]]

    return {
        "looks": LookSerializer(looks, many=True, context={**context, "showcase_products": serialized}).data,
        "rack": scene(Product.Showcase.RACK),
        "floating": scene(Product.Showcase.FLOATING),
    }

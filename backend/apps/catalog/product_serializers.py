from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.currency.serializers import MoneySerializer

from .models import Color, Product, ProductImage, ProductVariant, Size
from .serializers import CategorySummarySerializer


class SizeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Size
        fields = ["id", "name"]


class ColorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Color
        fields = ["id", "name", "hex_code"]


class ProductImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductImage
        fields = ["id", "image", "kind", "alt_text", "color"]


def absolute_url(request, url):
    return request.build_absolute_uri(url) if request else url


class PricedMixin:
    """Prix affichés dans la monnaie demandée, calculés par le serveur."""

    def _money(self, amount):
        return self.context["prices"].money(amount)

    def _price_pair(self, price):
        return {
            "price": self._money(price.final),
            "original_price": self._money(price.original) if price.is_discounted else None,
        }


class ProductVariantSerializer(PricedMixin, serializers.ModelSerializer):
    size = SizeSerializer(read_only=True)
    color = ColorSerializer(read_only=True)
    price = serializers.SerializerMethodField()
    original_price = serializers.SerializerMethodField()
    in_stock = serializers.SerializerMethodField()

    class Meta:
        model = ProductVariant
        fields = ["id", "sku", "size", "color", "price", "original_price", "in_stock"]

    def _price(self, variant):
        return self.context["calculator"].price(variant)

    @extend_schema_field(MoneySerializer)
    def get_price(self, variant):
        return self._money(self._price(variant).final)

    @extend_schema_field(MoneySerializer(allow_null=True))
    def get_original_price(self, variant):
        return self._price_pair(self._price(variant))["original_price"]

    def get_in_stock(self, variant) -> bool:
        return variant.stock > 0


class ProductListSerializer(PricedMixin, serializers.ModelSerializer):
    category = CategorySummarySerializer(read_only=True)
    price = serializers.SerializerMethodField(help_text="Prix le plus bas parmi les variantes.")
    original_price = serializers.SerializerMethodField()
    in_stock = serializers.SerializerMethodField()
    image = serializers.SerializerMethodField()
    colors = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = ["id", "name", "slug", "category", "price", "original_price", "in_stock", "is_featured", "image", "colors"]

    def _cheapest(self, product):
        calculator = self.context["calculator"]
        return min((calculator.price(v) for v in product.active_variants), key=lambda p: p.final)

    @extend_schema_field(MoneySerializer)
    def get_price(self, product):
        return self._money(self._cheapest(product).final)

    @extend_schema_field(MoneySerializer(allow_null=True))
    def get_original_price(self, product):
        return self._price_pair(self._cheapest(product))["original_price"]

    def get_in_stock(self, product) -> bool:
        return any(v.stock > 0 for v in product.active_variants)

    @extend_schema_field(serializers.URLField(allow_null=True))
    def get_image(self, product):
        # Une vue de dos ne sert jamais de vignette.
        image = next((i for i in product.images.all() if i.kind != ProductImage.Kind.BACK), None)
        return absolute_url(self.context.get("request"), image.image.url) if image else None

    @extend_schema_field(ColorSerializer(many=True))
    def get_colors(self, product):
        colors = {v.color.pk: v.color for v in product.active_variants if v.color is not None}
        ordered = sorted(colors.values(), key=lambda c: (c.position, c.name))
        return ColorSerializer(ordered, many=True).data


class ProductDetailSerializer(ProductListSerializer):
    breadcrumb = serializers.SerializerMethodField()
    images = ProductImageSerializer(many=True, read_only=True)
    sizes = serializers.SerializerMethodField()
    variants = serializers.SerializerMethodField()
    views = serializers.SerializerMethodField(help_text="Vues 3D par coloris (photos détourées), vide si aucune.")

    class Meta(ProductListSerializer.Meta):
        fields = ProductListSerializer.Meta.fields + ["description", "breadcrumb", "images", "sizes", "variants", "views"]

    def get_views(self, product) -> list[dict]:
        from .showcase import product_views  # import tardif : showcase importe ce module

        return product_views(product, self.context.get("request"))

    @extend_schema_field(CategorySummarySerializer(many=True))
    def get_breadcrumb(self, product):
        tree = self.context["tree"]
        chain = tree.ancestors(product.category) + [product.category]
        return CategorySummarySerializer(chain, many=True).data

    @extend_schema_field(SizeSerializer(many=True))
    def get_sizes(self, product):
        sizes = {v.size.pk: v.size for v in product.active_variants if v.size is not None}
        return SizeSerializer(sorted(sizes.values(), key=lambda s: (s.position, s.name)), many=True).data

    @extend_schema_field(ProductVariantSerializer(many=True))
    def get_variants(self, product):
        return ProductVariantSerializer(product.active_variants, many=True, context=self.context).data

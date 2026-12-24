from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.catalog.product_serializers import ColorSerializer, SizeSerializer
from apps.currency.serializers import MoneySerializer

from .models import MAX_QUANTITY_PER_LINE, CartItem
from .services import line_issue


class CartProductSerializer(serializers.Serializer):
    name = serializers.CharField()
    slug = serializers.SlugField()
    image = serializers.URLField(allow_null=True)


class CartItemSerializer(serializers.ModelSerializer):
    variant = serializers.IntegerField(source="variant_id", read_only=True)
    sku = serializers.CharField(source="variant.sku", read_only=True)
    product = serializers.SerializerMethodField()
    size = SizeSerializer(source="variant.size", read_only=True, allow_null=True)
    color = ColorSerializer(source="variant.color", read_only=True, allow_null=True)
    unit_price = serializers.SerializerMethodField()
    original_unit_price = serializers.SerializerMethodField()
    line_total = serializers.SerializerMethodField()
    issue = serializers.SerializerMethodField(help_text="Raison pour laquelle la ligne ne peut pas être commandée.")

    class Meta:
        model = CartItem
        fields = [
            "id", "variant", "sku", "product", "size", "color", "quantity",
            "unit_price", "original_unit_price", "line_total", "issue",
        ]

    def _price(self, item):
        return self.context["calculator"].price(item.variant)

    def _money(self, amount):
        return self.context["prices"].money(amount)

    @extend_schema_field(CartProductSerializer)
    def get_product(self, item):
        product = item.variant.product
        images = list(product.images.all())
        request = self.context.get("request")
        image = None
        if images:
            image = images[0].image.url
            image = request.build_absolute_uri(image) if request else image
        return {"name": product.name, "slug": product.slug, "image": image}

    @extend_schema_field(MoneySerializer)
    def get_unit_price(self, item):
        return self._money(self._price(item).final)

    @extend_schema_field(MoneySerializer(allow_null=True))
    def get_original_unit_price(self, item):
        price = self._price(item)
        return self._money(price.original) if price.is_discounted else None

    @extend_schema_field(MoneySerializer)
    def get_line_total(self, item):
        return self._money(self._price(item).final * item.quantity)

    def get_issue(self, item) -> str | None:
        return line_issue(item)


class CartSerializer(serializers.Serializer):
    items = CartItemSerializer(many=True)
    items_count = serializers.IntegerField()
    subtotal = MoneySerializer()
    can_checkout = serializers.BooleanField()


class AddItemSerializer(serializers.Serializer):
    variant = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1, max_value=MAX_QUANTITY_PER_LINE, default=1)


class UpdateItemSerializer(serializers.Serializer):
    quantity = serializers.IntegerField(min_value=1, max_value=MAX_QUANTITY_PER_LINE)


class MergeSerializer(serializers.Serializer):
    items = AddItemSerializer(many=True, allow_empty=False, max_length=100)


class MergeResultSerializer(serializers.Serializer):
    cart = CartSerializer()
    skipped = serializers.ListField(child=serializers.DictField())

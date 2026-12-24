from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.currency.models import Currency
from apps.currency.serializers import MoneySerializer
from apps.payments.serializers import PaymentSerializer

from .models import Order, OrderItem, OrderStatusChange


def cdf(amount):
    return {"amount": f"{amount:.2f}", "currency": Currency.CDF}


class QuoteRequestSerializer(serializers.Serializer):
    delivery_method = serializers.ChoiceField(choices=Order.DeliveryMethod.choices)
    address = serializers.IntegerField(required=False, help_text="Adresse (livraison à domicile).")
    pickup_point = serializers.IntegerField(required=False, help_text="Point de retrait.")
    recipient_name = serializers.CharField(required=False, max_length=150)
    recipient_phone = serializers.RegexField(
        r"^\+[1-9]\d{7,14}$", required=False, error_messages={"invalid": "Format international, ex. +243812345678."}
    )
    currency = serializers.ChoiceField(choices=Currency.choices, default=Currency.CDF, help_text="Monnaie de paiement.")
    coupon = serializers.CharField(required=False, allow_blank=True, max_length=40, help_text="Code promo.")
    note = serializers.CharField(required=False, allow_blank=True, max_length=1000)


class CheckoutSerializer(QuoteRequestSerializer):
    payment_method = serializers.CharField(help_text="Code d'un moyen de paiement (voir /payments/methods/).")


class QuoteLineSerializer(serializers.Serializer):
    variant = serializers.IntegerField()
    quantity = serializers.IntegerField()
    unit_price = MoneySerializer()
    line_total = MoneySerializer()


class QuoteSerializer(serializers.Serializer):
    lines = QuoteLineSerializer(many=True)
    subtotal = MoneySerializer()
    discount = MoneySerializer()
    shipping_fee = MoneySerializer()
    total = MoneySerializer()
    amount_due = MoneySerializer(help_text="Montant à payer dans la monnaie choisie.")
    exchange_rate = serializers.DecimalField(max_digits=12, decimal_places=4, allow_null=True)


def quote_data(quote):
    return {
        "lines": [
            {"variant": l.variant.pk, "quantity": l.quantity, "unit_price": cdf(l.price.final), "line_total": cdf(l.total)}
            for l in quote.lines
        ],
        "subtotal": cdf(quote.subtotal),
        "discount": cdf(quote.discount),
        "shipping_fee": cdf(quote.shipping_fee),
        "total": cdf(quote.total),
        "amount_due": {"amount": f"{quote.amount_due:.2f}", "currency": quote.currency},
        "exchange_rate": quote.rate.cdf_per_usd if quote.rate else None,
    }


class OrderItemSerializer(serializers.ModelSerializer):
    unit_price = serializers.SerializerMethodField()
    original_unit_price = serializers.SerializerMethodField()
    line_total = serializers.SerializerMethodField()

    class Meta:
        model = OrderItem
        fields = ["id", "product_name", "variant_label", "sku", "quantity", "unit_price", "original_unit_price", "line_total"]

    @extend_schema_field(MoneySerializer)
    def get_unit_price(self, item):
        return cdf(item.unit_price_cdf)

    @extend_schema_field(MoneySerializer(allow_null=True))
    def get_original_unit_price(self, item):
        return cdf(item.original_unit_price_cdf) if item.original_unit_price_cdf > item.unit_price_cdf else None

    @extend_schema_field(MoneySerializer)
    def get_line_total(self, item):
        return cdf(item.line_total_cdf)


class OrderStatusChangeSerializer(serializers.ModelSerializer):
    label = serializers.CharField(source="get_to_status_display")

    class Meta:
        model = OrderStatusChange
        fields = ["to_status", "label", "created_at"]


class OrderListSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    payment_status_label = serializers.CharField(source="get_payment_status_display", read_only=True)
    total = serializers.SerializerMethodField()
    amount_due = serializers.SerializerMethodField()
    items_count = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = [
            "reference", "status", "status_label", "payment_status", "payment_status_label",
            "total", "amount_due", "items_count", "created_at",
        ]

    @extend_schema_field(MoneySerializer)
    def get_total(self, order):
        return cdf(order.total_cdf)

    @extend_schema_field(MoneySerializer)
    def get_amount_due(self, order):
        return {"amount": f"{order.amount_due:.2f}", "currency": order.currency}

    def get_items_count(self, order) -> int:
        return sum(item.quantity for item in order.items.all())


class OrderDetailSerializer(OrderListSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    history = OrderStatusChangeSerializer(many=True, read_only=True)
    subtotal = serializers.SerializerMethodField()
    discount = serializers.SerializerMethodField()
    shipping_fee = serializers.SerializerMethodField()
    delivery_method_label = serializers.CharField(source="get_delivery_method_display", read_only=True)
    can_cancel = serializers.BooleanField(source="can_be_cancelled_by_customer", read_only=True)
    map_url = serializers.CharField(read_only=True, help_text="Lien Google Maps de la position de livraison (vide si aucune).")
    payments = PaymentSerializer(many=True, read_only=True)

    class Meta(OrderListSerializer.Meta):
        fields = OrderListSerializer.Meta.fields + [
            "items", "subtotal", "discount", "shipping_fee", "currency", "exchange_rate",
            "delivery_method", "delivery_method_label", "recipient_name", "recipient_phone",
            "shipping_address", "shipping_landmark", "delivery_latitude", "delivery_longitude", "map_url", "customer_note",
            "expires_at", "paid_at", "delivered_at", "cancelled_at", "can_cancel", "payments", "history",
        ]

    @extend_schema_field(MoneySerializer)
    def get_subtotal(self, order):
        return cdf(order.subtotal_cdf)

    @extend_schema_field(MoneySerializer)
    def get_discount(self, order):
        return cdf(order.discount_cdf)

    @extend_schema_field(MoneySerializer)
    def get_shipping_fee(self, order):
        return cdf(order.shipping_fee_cdf)

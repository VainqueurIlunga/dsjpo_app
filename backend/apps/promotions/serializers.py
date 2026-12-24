from rest_framework import serializers

from apps.currency.serializers import MoneySerializer

from .models import CatalogPromotion


class CatalogPromotionSerializer(serializers.ModelSerializer):
    class Meta:
        model = CatalogPromotion
        fields = ["id", "name", "percent_off", "starts_at", "ends_at"]


class CouponCheckSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=40)


class CouponCheckResultSerializer(serializers.Serializer):
    code = serializers.CharField()
    description = serializers.CharField()
    discount = MoneySerializer(help_text="Remise sur le panier actuel.")

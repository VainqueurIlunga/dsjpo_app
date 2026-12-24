from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.currency.serializers import MoneySerializer

from .models import Address, DeliveryZone, PickupPoint


class DeliveryZoneSerializer(serializers.ModelSerializer):
    fee = serializers.SerializerMethodField()

    class Meta:
        model = DeliveryZone
        fields = ["id", "city", "name", "fee", "min_days", "max_days"]

    @extend_schema_field(MoneySerializer)
    def get_fee(self, zone):
        return self.context["prices"].money(zone.fee)


class PickupPointSerializer(serializers.ModelSerializer):
    class Meta:
        model = PickupPoint
        fields = ["id", "name", "city", "address", "phone", "opening_hours"]


class AddressSerializer(serializers.ModelSerializer):
    zone = serializers.PrimaryKeyRelatedField(queryset=DeliveryZone.objects.filter(is_active=True))
    zone_detail = serializers.SerializerMethodField()
    latitude = serializers.DecimalField(max_digits=9, decimal_places=6, min_value=-90, max_value=90, required=False, allow_null=True)
    longitude = serializers.DecimalField(max_digits=9, decimal_places=6, min_value=-180, max_value=180, required=False, allow_null=True)
    map_url = serializers.CharField(read_only=True)

    class Meta:
        model = Address
        fields = [
            "id", "label", "full_name", "phone", "zone", "zone_detail",
            "neighborhood", "street", "landmark", "latitude", "longitude", "map_url", "is_default",
        ]
        read_only_fields = ["map_url"]

    def validate(self, attrs):
        latitude = attrs.get("latitude", getattr(self.instance, "latitude", None))
        longitude = attrs.get("longitude", getattr(self.instance, "longitude", None))
        if (latitude is None) != (longitude is None):
            raise serializers.ValidationError({"latitude": "Indiquez la latitude et la longitude, ou aucune des deux."})
        return attrs

    def get_zone_detail(self, address) -> str:
        return str(address.zone)

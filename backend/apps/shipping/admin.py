from django.contrib import admin
from django.utils.html import format_html

from .models import Address, DeliveryZone, PickupPoint


@admin.register(DeliveryZone)
class DeliveryZoneAdmin(admin.ModelAdmin):
    list_display = ["name", "city", "fee", "min_days", "max_days", "is_active", "position"]
    list_editable = ["fee", "is_active", "position"]
    list_filter = ["city", "is_active"]
    search_fields = ["name", "city"]


@admin.register(PickupPoint)
class PickupPointAdmin(admin.ModelAdmin):
    list_display = ["name", "city", "address", "phone", "is_active"]
    list_filter = ["city", "is_active"]


@admin.register(Address)
class AddressAdmin(admin.ModelAdmin):
    list_display = ["full_name", "user", "phone", "zone", "gps", "is_default"]
    search_fields = ["full_name", "phone", "user__email", "street"]
    list_filter = [("zone", admin.RelatedOnlyFieldListFilter)]
    autocomplete_fields = ["user"]
    list_select_related = ["user", "zone"]

    @admin.display(description="position")
    def gps(self, address):
        return format_html('<a href="{}" target="_blank" rel="noopener">Carte</a>', address.map_url) if address.map_url else "—"

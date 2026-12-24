from django.contrib import admin
from django.db.models import Count, Q

from .models import CatalogPromotion, Coupon, CouponRedemption


@admin.register(CatalogPromotion)
class CatalogPromotionAdmin(admin.ModelAdmin):
    list_display = ["name", "percent_off", "starts_at", "ends_at", "is_active"]
    list_filter = ["is_active"]
    search_fields = ["name"]
    autocomplete_fields = ["products", "categories"]


class CouponRedemptionInline(admin.TabularInline):
    model = CouponRedemption
    fields = ["created_at", "order", "user", "amount_cdf"]
    readonly_fields = fields
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Coupon)
class CouponAdmin(admin.ModelAdmin):
    list_display = ["code", "discount_type", "value", "min_subtotal_cdf", "uses", "usage_limit", "starts_at", "ends_at", "is_active"]
    list_filter = ["is_active", "discount_type"]
    search_fields = ["code", "description"]
    inlines = [CouponRedemptionInline]

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(
            _uses=Count("redemptions", filter=~Q(redemptions__order__status="cancelled"))
        )

    @admin.display(description="utilisations", ordering="_uses")
    def uses(self, obj):
        return obj._uses

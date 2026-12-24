from django.contrib import admin

from .models import Cart, CartItem


class CartItemInline(admin.TabularInline):
    model = CartItem
    fields = ["variant", "quantity"]
    readonly_fields = ["variant", "quantity"]
    extra = 0
    can_delete = False


@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    """Consultation des paniers en cours (utile pour le service client)."""

    list_display = ["user", "updated_at"]
    search_fields = ["user__email"]
    inlines = [CartItemInline]
    readonly_fields = ["user"]

    def has_add_permission(self, request):
        return False

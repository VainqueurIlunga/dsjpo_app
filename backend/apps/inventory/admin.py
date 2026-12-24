from django import forms
from django.contrib import admin, messages

from .models import StockMovement
from .services import InsufficientStock, adjust_stock


class StockMovementForm(forms.ModelForm):
    class Meta:
        model = StockMovement
        fields = ["variant", "delta", "reason", "reference", "note"]

    def clean(self):
        data = super().clean()
        variant, delta = data.get("variant"), data.get("delta")
        if delta == 0:
            self.add_error("delta", "La quantité ne peut pas être nulle.")
        elif variant is not None and delta is not None and variant.stock + delta < 0:
            self.add_error("delta", f"Stock actuel : {variant.stock}. Impossible de retirer {-delta}.")
        return data


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    form = StockMovementForm
    list_display = ["created_at", "variant", "delta", "stock_after", "reason", "reference", "created_by"]
    list_filter = ["reason", "created_at"]
    search_fields = ["variant__sku", "variant__product__name", "reference"]
    autocomplete_fields = ["variant"]
    list_select_related = ["variant__product", "variant__size", "variant__color", "created_by"]
    date_hierarchy = "created_at"

    def save_model(self, request, obj, form, change):
        try:
            movement = adjust_stock(
                obj.variant, obj.delta, obj.reason, user=request.user,
                reference=obj.reference, note=obj.note,
            )
        except InsufficientStock as exc:
            self.message_user(request, str(exc), messages.ERROR)
            return
        obj.pk, obj.stock_after, obj.created_at = movement.pk, movement.stock_after, movement.created_at

    # L'historique ne se modifie pas et ne se supprime pas.
    def has_change_permission(self, request, obj=None):
        return obj is None and super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        return False

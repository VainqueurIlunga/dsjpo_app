from django.contrib import admin

from .models import ExchangeRate


@admin.register(ExchangeRate)
class ExchangeRateAdmin(admin.ModelAdmin):
    list_display = ["__str__", "effective_from", "created_by", "note"]
    readonly_fields = ["created_by"]

    def save_model(self, request, obj, form, change):
        if not change:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)

    def has_change_permission(self, request, obj=None):
        # Un taux déjà utilisé ne se modifie pas : on en saisit un nouveau.
        return False

    def has_delete_permission(self, request, obj=None):
        return False

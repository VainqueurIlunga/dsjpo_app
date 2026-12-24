from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.forms import BaseUserCreationForm, UserChangeForm
from django.db.models import Count, Q, Sum
from django.urls import reverse
from django.utils.html import format_html

from apps.dashboard.templatetags.dsjpo_admin import badge, format_amount

from .models import User


class UserCreationForm(BaseUserCreationForm):
    class Meta:
        model = User
        fields = ("email",)


class UserEditForm(UserChangeForm):
    class Meta:
        model = User
        fields = "__all__"


class AccountTypeFilter(admin.SimpleListFilter):
    title = "type de compte"
    parameter_name = "type"

    def lookups(self, request, model_admin):
        return [("clients", "Clients"), ("team", "Équipe DSJPO")]

    def queryset(self, request, queryset):
        if self.value() == "clients":
            return queryset.filter(is_staff=False)
        if self.value() == "team":
            return queryset.filter(is_staff=True)
        return queryset


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    add_form = UserCreationForm
    form = UserEditForm
    ordering = ["-date_joined"]
    list_display = ["email", "full_name", "phone", "role", "orders_link", "total_paid", "is_active"]
    list_filter = [AccountTypeFilter, "groups", "is_active"]
    search_fields = ["email", "first_name", "last_name", "phone"]
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Informations personnelles", {"fields": ("first_name", "last_name", "phone")}),
        ("Permissions", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Dates importantes", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (None, {"classes": ("wide",), "fields": ("email", "usable_password", "password1", "password2")}),
    )

    def get_queryset(self, request):
        return (
            super().get_queryset(request)
            .prefetch_related("groups")
            .annotate(
                _orders=Count("orders", distinct=True),
                _paid=Sum("orders__total_cdf", filter=Q(orders__payment_status="paid")),
            )
        )

    @admin.display(description="nom", ordering="last_name")
    def full_name(self, user):
        return user.get_full_name() or "—"

    @admin.display(description="rôle")
    def role(self, user):
        if user.is_superuser:
            return badge("Super-administrateur", "brand")
        groups = [g.name for g in user.groups.all()]
        if user.is_staff:
            return badge(", ".join(groups) or "Équipe (sans rôle)", "info")
        return badge("Client", "muted")

    @admin.display(description="commandes", ordering="_orders")
    def orders_link(self, user):
        if not user._orders:
            return "0"
        url = reverse("admin:orders_order_changelist")
        return format_html('<a href="{}?user__id__exact={}">{}</a>', url, user.pk, user._orders)

    @admin.display(description="total payé", ordering="_paid")
    def total_paid(self, user):
        return format_amount(user._paid) if user._paid else "—"

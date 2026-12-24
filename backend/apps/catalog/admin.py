from django.conf import settings
from django.contrib import admin
from django.db.models import Prefetch, Sum
from django.urls import reverse
from django.utils.html import format_html

from apps.dashboard.templatetags.dsjpo_admin import badge, format_amount, stock_badge

from .models import Category, Color, Look, Product, ProductImage, ProductVariant, Size


class SubCategoryInline(admin.TabularInline):
    model = Category
    fk_name = "parent"
    fields = ["name", "slug", "position", "is_active"]
    extra = 0
    show_change_link = True
    verbose_name = "sous-catégorie"
    verbose_name_plural = "sous-catégories"


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ["full_path", "slug", "position", "is_active"]
    list_editable = ["position", "is_active"]
    list_filter = ["is_active", ("parent", admin.RelatedOnlyFieldListFilter)]
    search_fields = ["name", "slug", "parent__name"]
    list_select_related = ["parent__parent"]
    autocomplete_fields = ["parent"]
    inlines = [SubCategoryInline]
    fieldsets = (
        (None, {"fields": ("name", "parent", "description", "image")}),
        ("Affichage", {"fields": ("is_active", "position", "slug")}),
    )

    @admin.display(description="catégorie", ordering="name")
    def full_path(self, obj):
        return obj.full_path


# --- Tailles, couleurs, produits ------------------------------------------------


@admin.register(Size)
class SizeAdmin(admin.ModelAdmin):
    list_display = ["name", "position"]
    list_editable = ["position"]
    search_fields = ["name"]


@admin.register(Color)
class ColorAdmin(admin.ModelAdmin):
    list_display = ["swatch", "name", "hex_code", "position"]
    list_display_links = ["name"]
    list_editable = ["position"]
    search_fields = ["name"]

    @admin.display(description="")
    def swatch(self, obj):
        return format_html(
            '<span style="display:inline-block;width:18px;height:18px;border-radius:50%;'
            'background:{};border:1px solid #ccc"></span>', obj.hex_code,
        )


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    fields = ["image", "kind", "alt_text", "color", "position"]
    extra = 1


class ProductVariantInline(admin.TabularInline):
    model = ProductVariant
    fields = ["size", "color", "sku", "price", "stock", "is_active"]
    readonly_fields = ["stock"]
    extra = 1
    show_change_link = True


class StockStateFilter(admin.SimpleListFilter):
    title = "état du stock"
    parameter_name = "stock_state"

    def lookups(self, request, model_admin):
        return [("out", "Rupture"), ("low", f"Stock bas (≤ {settings.LOW_STOCK_THRESHOLD})"), ("ok", "Disponible")]

    def queryset(self, request, queryset):
        threshold = settings.LOW_STOCK_THRESHOLD
        match self.value():
            case "out":
                return queryset.filter(stock=0)
            case "low":
                return queryset.filter(stock__gt=0, stock__lte=threshold)
            case "ok":
                return queryset.filter(stock__gt=threshold)
        return queryset


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ["thumbnail", "name", "category", "price", "stock_status", "is_active", "is_featured"]
    list_display_links = ["thumbnail", "name"]
    list_editable = ["is_active", "is_featured"]
    list_per_page = 50
    list_filter = ["is_active", "is_featured", "showcase", ("category", admin.RelatedOnlyFieldListFilter)]
    search_fields = ["name", "slug", "variants__sku"]
    autocomplete_fields = ["category"]
    list_select_related = ["category"]
    inlines = [ProductVariantInline, ProductImageInline]
    fieldsets = (
        (None, {"fields": ("name", "category", "description", "base_price")}),
        ("Affichage", {"fields": ("is_active", "is_featured", "showcase", "slug")}),
    )

    def get_queryset(self, request):
        return (
            super().get_queryset(request)
            .annotate(_total_stock=Sum("variants__stock"))
            .prefetch_related(Prefetch("images", queryset=ProductImage.objects.order_by("position", "id")))
        )

    @admin.display(description="")
    def thumbnail(self, obj):
        images = list(obj.images.all())
        if not images:
            return badge("sans photo", "muted")
        return format_html('<img class="dsjpo-thumb" src="{}" alt="">', images[0].image.url)

    @admin.display(description="prix", ordering="base_price")
    def price(self, obj):
        return format_amount(obj.base_price)

    @admin.display(description="stock total", ordering="_total_stock")
    def stock_status(self, obj):
        return stock_badge(obj._total_stock or 0, settings.LOW_STOCK_THRESHOLD)


@admin.register(ProductVariant)
class ProductVariantAdmin(admin.ModelAdmin):
    """Vue « inventaire » : toutes les variantes et leur stock."""

    list_display = ["sku", "product", "size", "color", "unit_price", "stock_status", "is_active", "restock_link"]
    list_filter = [StockStateFilter, "is_active", "size", "color"]
    list_per_page = 100
    search_fields = ["sku", "product__name"]
    list_select_related = ["product", "size", "color"]
    autocomplete_fields = ["product"]
    readonly_fields = ["stock"]
    ordering = ["stock", "product__name"]

    @admin.display(description="prix")
    def unit_price(self, obj):
        return format_amount(obj.unit_price)

    @admin.display(description="stock", ordering="stock")
    def stock_status(self, obj):
        return stock_badge(obj.stock, settings.LOW_STOCK_THRESHOLD)

    @admin.display(description="")
    def restock_link(self, obj):
        url = reverse("admin:inventory_stockmovement_add")
        return format_html('<a href="{}?variant={}&amp;reason=restock">+ stock</a>', url, obj.pk)


@admin.register(Look)
class LookAdmin(admin.ModelAdmin):
    list_display = ["silhouette", "name", "pieces", "position", "is_active"]
    list_display_links = ["silhouette", "name"]
    list_editable = ["position", "is_active"]
    search_fields = ["name"]
    autocomplete_fields = ["products"]

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related("products")

    @admin.display(description="")
    def silhouette(self, obj):
        return format_html('<img class="dsjpo-thumb" src="{}" alt="">', obj.image.url) if obj.image else ""

    @admin.display(description="pièces")
    def pieces(self, obj):
        return ", ".join(p.name for p in obj.products.all()) or badge("aucune pièce", "muted")

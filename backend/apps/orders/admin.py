import csv

from django.contrib import admin, messages
from django.http import HttpResponse, HttpResponseNotAllowed
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils import timezone
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from rest_framework.exceptions import ValidationError

from apps.dashboard.templatetags.dsjpo_admin import (
    ORDER_STATUS_TONE,
    PAYMENT_STATUS_TONE,
    badge,
    format_amount,
)

from . import services
from .models import Order, OrderItem, OrderStatusChange

S = Order.Status

# Libellés des boutons de la fiche commande (la confirmation vient du paiement, pas d'un bouton).
STATUS_BUTTONS = {
    S.PROCESSING: "Passer en préparation",
    S.SHIPPED: "Remettre au livreur",
    S.READY_FOR_PICKUP: "Prête au retrait",
    S.DELIVERED: "Marquer comme livrée",
    S.CANCELLED: "Annuler la commande",
}


def available_buttons(order):
    buttons = []
    for status, label in STATUS_BUTTONS.items():
        if status not in services.TRANSITIONS[order.status]:
            continue
        if status == S.SHIPPED and order.delivery_method != Order.DeliveryMethod.HOME:
            continue
        if status == S.READY_FOR_PICKUP and order.delivery_method != Order.DeliveryMethod.PICKUP:
            continue
        buttons.append({"status": status, "label": label, "danger": status == S.CANCELLED})
    return buttons


def error_text(exc):
    detail = exc.detail
    if isinstance(detail, dict):
        detail = [m for messages_ in detail.values() for m in (messages_ if isinstance(messages_, list) else [messages_])]
    return " ".join(str(m) for m in detail)


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    fields = ["product_name", "variant_label", "sku", "quantity", "unit_price", "line_total"]
    readonly_fields = fields
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False

    @admin.display(description="prix unitaire")
    def unit_price(self, item):
        return format_amount(item.unit_price_cdf)

    @admin.display(description="total")
    def line_total(self, item):
        return format_amount(item.line_total_cdf)


class OrderStatusChangeInline(admin.TabularInline):
    model = OrderStatusChange
    fields = ["created_at", "from_status", "to_status", "changed_by", "note"]
    readonly_fields = fields
    extra = 0
    can_delete = False
    verbose_name_plural = "historique"

    def has_add_permission(self, request, obj=None):
        return False


def status_action(new_status, label):
    @admin.action(description=label, permissions=["change"])
    def apply(modeladmin, request, queryset):
        done, errors = 0, []
        for order in queryset:
            try:
                services.change_status(order, new_status, by=request.user, note="Action groupée")
                done += 1
            except ValidationError as exc:
                errors.append(f"{order.reference} : {error_text(exc)}")
        if done:
            modeladmin.message_user(request, f"{done} commande(s) mise(s) à jour.", messages.SUCCESS)
        for error in errors:
            modeladmin.message_user(request, error, messages.ERROR)

    apply.__name__ = f"mark_{new_status}"
    return apply


class ToHandleFilter(admin.SimpleListFilter):
    title = "à traiter"
    parameter_name = "todo"

    def lookups(self, request, model_admin):
        return [
            ("prepare", "À préparer ou en préparation"),
            ("deliver", "En livraison ou prêtes au retrait"),
            ("cash", "Espèces à encaisser"),
            ("refund", "Remboursements à effectuer"),
        ]

    def queryset(self, request, queryset):
        match self.value():
            case "prepare":
                return queryset.filter(status__in=[S.CONFIRMED, S.PROCESSING])
            case "deliver":
                return queryset.filter(status__in=[S.SHIPPED, S.READY_FOR_PICKUP])
            case "cash":
                return queryset.filter(status=S.DELIVERED, payment_status=Order.PaymentStatus.UNPAID)
            case "refund":
                return queryset.filter(payment_status=Order.PaymentStatus.REFUND_DUE)
        return queryset


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = [
        "reference", "created", "customer", "status_badge", "payment_badge",
        "total", "to_pay", "delivery",
    ]
    list_filter = [ToHandleFilter, "status", "payment_status", "delivery_method", "currency", "created_at"]
    search_fields = ["reference", "user__email", "recipient_name", "recipient_phone"]
    date_hierarchy = "created_at"
    list_select_related = ["user"]
    list_per_page = 50
    inlines = [OrderItemInline, OrderStatusChangeInline]
    actions = [
        status_action(S.PROCESSING, "Passer en préparation"),
        status_action(S.SHIPPED, "Remettre au livreur"),
        status_action(S.READY_FOR_PICKUP, "Marquer « prête au retrait »"),
        status_action(S.DELIVERED, "Marquer « livrée »"),
        status_action(S.CANCELLED, "Annuler (remet le stock en vente)"),
        "export_csv",
        "mark_refunded",
    ]
    fieldsets = (
        (None, {"fields": ("reference", "user", "created_at", "status", "payment_status")}),
        ("Montants", {"fields": (
            "subtotal_display", "discount_display", "shipping_display", "total_display",
            "currency", "exchange_rate", "amount_due_display",
        )}),
        ("Livraison", {"fields": (
            "delivery_method", "delivery_zone", "pickup_point", "recipient_name", "recipient_phone",
            "shipping_address", "shipping_landmark", "delivery_map", "customer_note",
        )}),
        ("Dates", {"fields": ("expires_at", "paid_at", "delivered_at", "cancelled_at")}),
    )

    # Une commande est un document : elle ne change qu'à travers les boutons de statut.
    def get_readonly_fields(self, request, obj=None):
        return [f.name for f in Order._meta.fields] + [
            "created_at", "subtotal_display", "discount_display", "shipping_display",
            "total_display", "amount_due_display", "delivery_map",
        ]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    # --- Colonnes ---------------------------------------------------------------

    @admin.display(description="date", ordering="created_at")
    def created(self, order):
        return timezone.localtime(order.created_at).strftime("%d/%m/%y %H:%M")

    @admin.display(description="livraison", ordering="delivery_method")
    def delivery(self, order):
        return "Domicile" if order.delivery_method == Order.DeliveryMethod.HOME else "Retrait"

    @admin.display(description="client", ordering="recipient_name")
    def customer(self, order):
        return order.recipient_name

    @admin.display(description="statut", ordering="status")
    def status_badge(self, order):
        return badge(order.get_status_display(), ORDER_STATUS_TONE[order.status])

    @admin.display(description="paiement", ordering="payment_status")
    def payment_badge(self, order):
        return badge(order.get_payment_status_display(), PAYMENT_STATUS_TONE[order.payment_status])

    @admin.display(description="total", ordering="total_cdf")
    def total(self, order):
        return format_amount(order.total_cdf)

    @admin.display(description="à payer")
    def to_pay(self, order):
        return format_amount(order.amount_due, order.currency)

    @admin.display(description="position GPS")
    def delivery_map(self, order):
        if not order.map_url:
            return "— (le client n'a pas indiqué de position)"
        return format_html('<a href="{}" target="_blank" rel="noopener">Ouvrir dans Google Maps</a> <span style="color:#667089">({}, {})</span>',
                           order.map_url, order.delivery_latitude, order.delivery_longitude)

    @admin.display(description="sous-total")
    def subtotal_display(self, order):
        return format_amount(order.subtotal_cdf)

    @admin.display(description="réduction")
    def discount_display(self, order):
        return format_amount(order.discount_cdf)

    @admin.display(description="livraison")
    def shipping_display(self, order):
        return format_amount(order.shipping_fee_cdf)

    @admin.display(description="total")
    def total_display(self, order):
        return format_amount(order.total_cdf)

    @admin.display(description="montant à payer")
    def amount_due_display(self, order):
        return format_amount(order.amount_due, order.currency)

    # --- Fiche commande : boutons de statut et bon de livraison ------------------

    def get_urls(self):
        view = self.admin_site.admin_view
        return [
            path("<int:object_id>/status/<str:status>/", view(self.change_status_view), name="orders_order_status"),
            path("<int:object_id>/slip/", view(self.slip_view), name="orders_order_slip"),
        ] + super().get_urls()

    def change_view(self, request, object_id, form_url="", extra_context=None):
        order = self.get_object(request, object_id)
        if order is not None:
            extra_context = {
                **(extra_context or {}),
                "status_buttons": available_buttons(order) if self.has_change_permission(request, order) else [],
                "status_badge_html": self.status_badge(order),
                "payment_badge_html": self.payment_badge(order),
            }
        return super().change_view(request, object_id, form_url, extra_context)

    def change_status_view(self, request, object_id, status):
        if request.method != "POST":
            return HttpResponseNotAllowed(["POST"])
        order = get_object_or_404(Order, pk=object_id)
        if not self.has_change_permission(request, order):
            self.message_user(request, "Vous n'avez pas le droit de modifier cette commande.", messages.ERROR)
        elif status not in {b["status"] for b in available_buttons(order)}:
            self.message_user(request, "Ce changement de statut n'est pas possible.", messages.ERROR)
        else:
            try:
                order = services.change_status(order, status, by=request.user, note=request.POST.get("note", "")[:255])
                self.message_user(request, f"{order.reference} : {order.get_status_display()}.", messages.SUCCESS)
            except ValidationError as exc:
                self.message_user(request, error_text(exc), messages.ERROR)
        return redirect(reverse("admin:orders_order_change", args=[object_id]))

    def slip_view(self, request, object_id):
        order = get_object_or_404(Order.objects.prefetch_related("items", "payments"), pk=object_id)
        if not self.has_view_permission(request, order):
            return redirect("admin:index")
        cash = any(p.provider == "cash_on_delivery" for p in order.payments.all())
        qr_svg = ""
        if order.map_url:
            import qrcode
            import qrcode.image.svg

            qr_svg = mark_safe(qrcode.make(order.map_url, image_factory=qrcode.image.svg.SvgPathImage, box_size=8).to_string(encoding="unicode"))
        return TemplateResponse(request, "admin/orders/order/slip.html", {
            "order": order,
            "qr_svg": qr_svg,
            "collect_cash": cash and order.payment_status == Order.PaymentStatus.UNPAID,
            "printed_at": timezone.localtime(),
        })

    # --- Actions ---------------------------------------------------------------

    @admin.action(description="Exporter en CSV (Excel)", permissions=["view"])
    def export_csv(self, request, queryset):
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="commandes-dsjpo-{timezone.localdate():%Y-%m-%d}.csv"'
        response.write("﻿")  # accents corrects à l'ouverture dans Excel
        writer = csv.writer(response, delimiter=";")
        writer.writerow([
            "Numéro", "Date", "Client (e-mail)", "Destinataire", "Téléphone", "Statut", "Paiement",
            "Sous-total CDF", "Réduction CDF", "Livraison CDF", "Total CDF", "Monnaie", "Montant à payer",
            "Taux USD", "Mode de livraison", "Adresse",
        ])
        for order in queryset.select_related("user").order_by("created_at"):
            writer.writerow([
                order.reference, timezone.localtime(order.created_at).strftime("%d/%m/%Y %H:%M"), order.user.email,
                order.recipient_name, order.recipient_phone, order.get_status_display(),
                order.get_payment_status_display(), order.subtotal_cdf, order.discount_cdf,
                order.shipping_fee_cdf, order.total_cdf, order.currency, order.amount_due,
                order.exchange_rate or "", order.get_delivery_method_display(), order.shipping_address,
            ])
        return response

    def has_manage_refunds_permission(self, request):
        return request.user.has_perm("orders.manage_refunds")

    @admin.action(description="Marquer « remboursée » (après remboursement effectué)", permissions=["manage_refunds"])
    def mark_refunded(self, request, queryset):
        updated = queryset.filter(payment_status=Order.PaymentStatus.REFUND_DUE)
        for order in updated:
            order.payment_status = Order.PaymentStatus.REFUNDED
            order.save(update_fields=["payment_status", "updated_at"])
            services.record_status(order, order.status, order.status, by=request.user, note="Remboursement effectué")
        self.message_user(request, f"{len(updated)} commande(s) marquée(s) remboursée(s).", messages.SUCCESS)

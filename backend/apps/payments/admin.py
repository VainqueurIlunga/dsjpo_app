from django.contrib import admin, messages
from django.http import FileResponse, Http404, HttpResponseNotAllowed
from django.shortcuts import get_object_or_404, redirect
from django.urls import path, reverse
from django.utils.html import format_html
from rest_framework.exceptions import ValidationError

from apps.dashboard.templatetags.dsjpo_admin import PAYMENT_TONE, badge, format_amount

from . import manual
from .models import ManualPaymentAccount, Payment, PaymentEvent, PaymentProof
from .services import apply_result


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ["reference", "order", "method", "status_badge", "amount_display", "created_at", "completed_at"]
    list_filter = ["status", "provider", "currency", "created_at"]
    search_fields = ["reference", "provider_reference", "order__reference", "order__user__email"]
    list_select_related = ["order"]
    actions = ["confirm_cash_received"]

    @admin.display(description="moyen de paiement", ordering="provider")
    def method(self, payment):
        return payment.get_provider_display()

    @admin.display(description="statut", ordering="status")
    def status_badge(self, payment):
        return badge(payment.get_status_display(), PAYMENT_TONE[payment.status])

    @admin.display(description="montant", ordering="amount")
    def amount_display(self, payment):
        return format_amount(payment.amount, payment.currency)

    def get_readonly_fields(self, request, obj=None):
        return [f.name for f in Payment._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.action(description="Confirmer l'encaissement en espèces", permissions=["change"])
    def confirm_cash_received(self, request, queryset):
        done = 0
        for payment in queryset.filter(provider="cash_on_delivery", status=Payment.Status.PENDING):
            apply_result(payment.reference, Payment.Status.SUCCEEDED, by=request.user)
            done += 1
        level = messages.SUCCESS if done else messages.WARNING
        self.message_user(request, f"{done} encaissement(s) confirmé(s).", level)


@admin.register(PaymentEvent)
class PaymentEventAdmin(admin.ModelAdmin):
    list_display = ["received_at", "provider", "payment", "accepted", "error"]
    list_filter = ["provider", "accepted"]
    readonly_fields = ["received_at", "provider", "payment", "payload", "accepted", "error"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


# --- Mobile Money manuel : numéros DSJPO et preuves de paiement -------------------

PROOF_TONE = {"submitted": "warning", "accepted": "success", "rejected": "muted"}


@admin.register(ManualPaymentAccount)
class ManualPaymentAccountAdmin(admin.ModelAdmin):
    list_display = ["operator", "number", "account_name", "accepts_cdf", "accepts_usd", "is_active", "position"]
    list_editable = ["is_active", "position"]
    list_filter = ["operator", "is_active"]


@admin.register(PaymentProof)
class PaymentProofAdmin(admin.ModelAdmin):
    list_display = ["created_at", "order_link", "operator", "transaction_reference", "expected", "status_badge", "duplicate_warning"]
    list_filter = ["status", "operator", "created_at"]
    search_fields = ["transaction_reference", "payment__order__reference", "sender_phone", "submitted_by__email"]
    list_select_related = ["payment__order", "submitted_by"]
    fields = ["order_link", "expected", "operator", "transaction_reference", "sender_phone", "submitted_by",
              "created_at", "preview", "status", "rejection_reason", "reviewed_by", "reviewed_at"]
    readonly_fields = fields
    actions = ["accept_selected"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    # --- Colonnes -----------------------------------------------------------------

    @admin.display(description="commande", ordering="payment__order__reference")
    def order_link(self, proof):
        order = proof.payment.order
        return format_html('<a href="{}">{}</a>', reverse("admin:orders_order_change", args=[order.pk]), order.reference)

    @admin.display(description="montant attendu")
    def expected(self, proof):
        return format_amount(proof.payment.amount, proof.payment.currency)

    @admin.display(description="statut", ordering="status")
    def status_badge(self, proof):
        return badge(proof.get_status_display(), PROOF_TONE[proof.status])

    @admin.display(description="contrôle")
    def duplicate_warning(self, proof):
        others = PaymentProof.objects.filter(operator=proof.operator, transaction_reference=proof.transaction_reference).exclude(pk=proof.pk)
        return badge("Référence déjà vue", "danger") if others.exists() else "—"

    @admin.display(description="capture")
    def preview(self, proof):
        url = reverse("admin:payments_paymentproof_image", args=[proof.pk])
        return format_html('<a href="{0}" target="_blank" rel="noopener"><img src="{0}" alt="Capture du paiement" '
                           'style="max-width:420px;max-height:640px;border-radius:12px;border:1px solid #ddd"></a>', url)

    # --- Capture (fichier privé) et décisions --------------------------------------

    def get_urls(self):
        view = self.admin_site.admin_view
        return [
            path("<int:object_id>/image/", view(self.image_view), name="payments_paymentproof_image"),
            path("<int:object_id>/review/", view(self.review_view), name="payments_paymentproof_review"),
        ] + super().get_urls()

    def image_view(self, request, object_id):
        proof = get_object_or_404(PaymentProof, pk=object_id)
        if not self.has_view_permission(request, proof):
            raise Http404
        response = FileResponse(proof.image.open("rb"))
        response["Cache-Control"] = "private, no-store"
        return response

    def review_view(self, request, object_id):
        if request.method != "POST":
            return HttpResponseNotAllowed(["POST"])
        proof = get_object_or_404(PaymentProof, pk=object_id)
        if not self.has_change_permission(request, proof):
            self.message_user(request, "Vous n'avez pas le droit de vérifier les paiements.", messages.ERROR)
        else:
            try:
                if request.POST.get("decision") == "accept":
                    manual.accept_proof(proof, request.user)
                    self.message_user(request, f"Paiement accepté : la commande {proof.payment.order.reference} est payée.", messages.SUCCESS)
                else:
                    manual.reject_proof(proof, request.user, request.POST.get("reason", ""))
                    self.message_user(request, "Preuve refusée : le client peut en envoyer une nouvelle.", messages.WARNING)
            except ValidationError as exc:
                detail = exc.detail
                text = " ".join(str(m) for v in (detail.values() if isinstance(detail, dict) else [detail]) for m in (v if isinstance(v, list) else [v]))
                self.message_user(request, text, messages.ERROR)
        return redirect(reverse("admin:payments_paymentproof_change", args=[object_id]))

    def change_view(self, request, object_id, form_url="", extra_context=None):
        proof = self.get_object(request, object_id)
        extra_context = {
            **(extra_context or {}),
            "can_review": bool(proof and proof.status == PaymentProof.Status.SUBMITTED and self.has_change_permission(request, proof)),
        }
        return super().change_view(request, object_id, form_url, extra_context)

    @admin.action(description="Accepter les preuves sélectionnées (paiement reçu)", permissions=["change"])
    def accept_selected(self, request, queryset):
        done = 0
        for proof in queryset.filter(status=PaymentProof.Status.SUBMITTED):
            manual.accept_proof(proof, request.user)
            done += 1
        self.message_user(request, f"{done} paiement(s) accepté(s).", messages.SUCCESS if done else messages.WARNING)

from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.orders.models import Order
from apps.orders.services import change_status, record_status

from .models import Payment
from .providers import get_provider

P = Payment.Status


def validate_method(code, currency):
    provider = get_provider(code)
    if provider is None:
        raise ValidationError({"payment_method": "Moyen de paiement inconnu."})
    if currency not in provider.currencies:
        raise ValidationError({"payment_method": f"{provider.label} n'accepte pas les paiements en {currency}."})
    return provider


@transaction.atomic
def start_payment(order, code, request=None):
    order = Order.objects.select_for_update().get(pk=order.pk)
    if order.status != Order.Status.PENDING or order.payment_status != Order.PaymentStatus.UNPAID:
        raise ValidationError({"order": "Cette commande n'attend pas de paiement."})
    provider = validate_method(code, order.currency)

    # Une nouvelle tentative remplace les précédentes restées sans réponse.
    order.payments.filter(status=P.PENDING).update(status=P.CANCELLED, completed_at=timezone.now())

    payment = Payment.objects.create(order=order, provider=code, amount=order.amount_due, currency=order.currency)
    initiation = provider.initiate(payment, request)
    payment.checkout_url = initiation.checkout_url
    payment.instructions = initiation.instructions
    payment.provider_reference = initiation.provider_reference
    payment.save()

    timeout = getattr(provider, "timeout_minutes", None)
    if timeout and provider.online:
        order.expires_at = timezone.now() + timedelta(minutes=timeout)
        order.save(update_fields=["expires_at", "updated_at"])
    if not provider.online:
        change_status(order, Order.Status.CONFIRMED, note=f"Paiement prévu : {provider.label}")
    return payment


@transaction.atomic
def apply_result(payment_reference, status, *, amount=None, currency=None, provider_reference="", reason="", by=None):
    """Enregistre le résultat d'un paiement. Idempotent : une même notification
    reçue plusieurs fois ne produit son effet qu'une seule fois."""
    payment = Payment.objects.select_for_update().filter(reference=payment_reference).first()
    if payment is None:
        raise ValidationError({"reference": "Paiement inconnu."})
    if payment.status in (P.SUCCEEDED, P.REFUNDED):
        return payment
    if provider_reference and not payment.provider_reference:
        payment.provider_reference = provider_reference

    if status == P.SUCCEEDED:
        if amount is not None and (Decimal(amount) != payment.amount or currency != payment.currency):
            payment.status = P.FAILED
            payment.failure_reason = (
                f"Montant reçu incohérent : {amount} {currency} au lieu de {payment.amount} {payment.currency}."
            )
            payment.completed_at = timezone.now()
            payment.save()
            return payment
        payment.status = P.SUCCEEDED
        payment.completed_at = timezone.now()
        payment.save()
        _mark_order_paid(payment, by)
    elif status in (P.FAILED, P.CANCELLED):
        payment.status = status
        payment.failure_reason = reason[:255]
        payment.completed_at = timezone.now()
        payment.save()
    else:
        raise ValidationError({"status": f"Statut de paiement inattendu : {status}."})
    return payment


def _mark_order_paid(payment, by):
    order = Order.objects.select_for_update().get(pk=payment.order_id)
    if order.payment_status == Order.PaymentStatus.PAID:
        record_status(order, order.status, order.status, by=by,
                      note=f"Paiement en double ({payment.reference}) : à rembourser.")
        return
    if order.status == Order.Status.CANCELLED:
        order.payment_status = Order.PaymentStatus.REFUND_DUE
        order.save(update_fields=["payment_status", "updated_at"])
        record_status(order, order.status, order.status, by=by,
                      note=f"Paiement reçu après annulation ({payment.reference}) : à rembourser.")
        return
    order.payment_status = Order.PaymentStatus.PAID
    order.paid_at = timezone.now()
    order.save(update_fields=["payment_status", "paid_at", "updated_at"])
    if order.status == Order.Status.PENDING:
        change_status(order, Order.Status.CONFIRMED, by=by, note=f"Paiement reçu ({payment.get_provider_display()})")


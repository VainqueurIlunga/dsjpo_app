"""Preuves de paiement Mobile Money : envoi par le client, vérification par l'équipe."""

from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from PIL import Image, UnidentifiedImageError
from rest_framework.exceptions import ValidationError

from apps.orders.models import Order
from apps.orders.services import record_status

from .models import Payment, PaymentProof
from .providers.manual import CODE
from .services import apply_result

ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}


def normalize_reference(value):
    return "".join(str(value).split()).upper()


def validate_image(upload):
    if upload.size > settings.PAYMENT_PROOF_MAX_BYTES:
        raise ValidationError({"image": "La capture ne doit pas dépasser 5 Mo."})
    try:
        image = Image.open(upload)
        image.verify()
        kind = image.format
    except (UnidentifiedImageError, OSError):
        raise ValidationError({"image": "Ce fichier n'est pas une image lisible (JPEG, PNG ou WEBP)."})
    finally:
        upload.seek(0)
    if kind not in ALLOWED_FORMATS:
        raise ValidationError({"image": "Formats acceptés : JPEG, PNG ou WEBP."})


def awaiting_proof(order):
    """Dernier paiement Mobile Money manuel en attente d'une preuve, ou None."""
    payment = order.payments.order_by("-created_at").first()
    if (
        payment is None
        or payment.provider != CODE
        or payment.status != Payment.Status.PENDING
        or order.status != Order.Status.PENDING
        or order.payment_status != Order.PaymentStatus.UNPAID
    ):
        return None
    if payment.proofs.filter(status=PaymentProof.Status.SUBMITTED).exists():
        return None
    return payment


@transaction.atomic
def submit_proof(order, user, *, operator, transaction_reference, image, sender_phone=""):
    order = Order.objects.select_for_update().get(pk=order.pk)
    payment = awaiting_proof(order)
    if payment is None:
        raise ValidationError({"order": "Cette commande n'attend pas de preuve de paiement."})
    reference = normalize_reference(transaction_reference)
    if len(reference) < 4:
        raise ValidationError({"transaction_reference": "Indiquez la référence de transaction reçue par SMS."})
    if PaymentProof.objects.filter(operator=operator, transaction_reference=reference).exclude(status=PaymentProof.Status.REJECTED).exists():
        raise ValidationError({"transaction_reference": "Cette référence de transaction a déjà été utilisée."})
    validate_image(image)

    proof = PaymentProof.objects.create(
        payment=payment, operator=operator, transaction_reference=reference,
        sender_phone=sender_phone, image=image, submitted_by=user,
    )
    # Pendant la vérification, la commande n'expire pas.
    order.expires_at = None
    order.save(update_fields=["expires_at", "updated_at"])
    record_status(order, order.status, order.status, by=user, note=f"Preuve de paiement envoyée ({proof.get_operator_display()} {reference})")
    return proof


def _lock(proof):
    proof = PaymentProof.objects.select_for_update().select_related("payment__order").get(pk=proof.pk)
    if proof.status != PaymentProof.Status.SUBMITTED:
        raise ValidationError({"status": "Cette preuve a déjà été traitée."})
    return proof


@transaction.atomic
def accept_proof(proof, by):
    proof = _lock(proof)
    proof.status = PaymentProof.Status.ACCEPTED
    proof.reviewed_by, proof.reviewed_at = by, timezone.now()
    proof.save()
    # Même chemin qu'un paiement en ligne réussi : commande payée puis confirmée.
    apply_result(proof.payment.reference, Payment.Status.SUCCEEDED, provider_reference=proof.transaction_reference, by=by)
    return proof


@transaction.atomic
def reject_proof(proof, by, reason):
    reason = (reason or "").strip()
    if not reason:
        raise ValidationError({"rejection_reason": "Indiquez le motif du refus : il sera montré au client."})
    proof = _lock(proof)
    proof.status = PaymentProof.Status.REJECTED
    proof.rejection_reason = reason[:255]
    proof.reviewed_by, proof.reviewed_at = by, timezone.now()
    proof.save()
    order = Order.objects.select_for_update().get(pk=proof.payment.order_id)
    if order.status == Order.Status.PENDING:
        # Le client dispose à nouveau du délai complet pour renvoyer une preuve.
        order.expires_at = timezone.now() + timedelta(minutes=settings.MANUAL_PAYMENT_TIMEOUT_MINUTES)
        order.save(update_fields=["expires_at", "updated_at"])
    record_status(order, order.status, order.status, by=by, note=f"Preuve de paiement refusée : {proof.rejection_reason}")
    return proof

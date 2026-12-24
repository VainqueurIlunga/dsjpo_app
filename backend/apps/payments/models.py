import secrets

from django.conf import settings
from django.db import models

from apps.accounts.models import phone_validator
from apps.core.models import TimeStampedModel
from apps.currency.models import Currency

from .storage import private_storage, proof_upload_path


class Payment(TimeStampedModel):
    """Une tentative de paiement d'une commande auprès d'un prestataire."""

    class Status(models.TextChoices):
        PENDING = "pending", "En attente"
        SUCCEEDED = "succeeded", "Réussi"
        FAILED = "failed", "Échoué"
        CANCELLED = "cancelled", "Abandonné"
        REFUNDED = "refunded", "Remboursé"

    reference = models.CharField(
        "référence DSJPO", max_length=32, unique=True, editable=False,
        help_text="Transmise au prestataire pour retrouver le paiement.",
    )
    order = models.ForeignKey("orders.Order", verbose_name="commande", related_name="payments", on_delete=models.PROTECT)
    provider = models.CharField("moyen de paiement", max_length=30)
    status = models.CharField("statut", max_length=20, choices=Status.choices, default=Status.PENDING)
    amount = models.DecimalField("montant", max_digits=14, decimal_places=2)
    currency = models.CharField("monnaie", max_length=3, choices=Currency.choices)
    provider_reference = models.CharField("référence du prestataire", max_length=100, blank=True)
    checkout_url = models.URLField("lien de paiement", max_length=500, blank=True)
    instructions = models.TextField("instructions", blank=True)
    failure_reason = models.CharField("motif d'échec", max_length=255, blank=True)
    completed_at = models.DateTimeField("terminé le", null=True, blank=True)

    class Meta:
        verbose_name = "paiement"
        verbose_name_plural = "paiements"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["provider", "provider_reference"], condition=~models.Q(provider_reference=""),
                name="unique_provider_reference",
            ),
        ]

    def __str__(self):
        return f"{self.reference} ({self.get_status_display()})"

    def get_provider_display(self):
        from .providers import get_provider

        provider = get_provider(self.provider)
        return provider.label if provider else self.provider

    def save(self, *args, **kwargs):
        if not self.reference:
            self.reference = "PAY-" + secrets.token_hex(8).upper()
        super().save(*args, **kwargs)


class PaymentEvent(models.Model):
    """Journal brut des notifications reçues des prestataires (audit et litiges)."""

    provider = models.CharField("prestataire", max_length=30)
    payment = models.ForeignKey(Payment, related_name="events", on_delete=models.SET_NULL, null=True, blank=True)
    payload = models.JSONField("contenu", default=dict)
    accepted = models.BooleanField("acceptée", default=False)
    error = models.CharField("erreur", max_length=255, blank=True)
    received_at = models.DateTimeField("reçue le", auto_now_add=True)

    class Meta:
        verbose_name = "notification de paiement"
        verbose_name_plural = "notifications de paiement"
        ordering = ["-received_at"]


class MobileMoneyOperator(models.TextChoices):
    MPESA = "mpesa", "M-Pesa (Vodacom)"
    AIRTEL = "airtel", "Airtel Money"
    ORANGE = "orange", "Orange Money"
    AFRIMONEY = "afrimoney", "Afrimoney (Africell)"


class ManualPaymentAccount(TimeStampedModel):
    """Numéro Mobile Money de DSJPO sur lequel les clients envoient leur paiement."""

    operator = models.CharField("opérateur", max_length=20, choices=MobileMoneyOperator.choices)
    number = models.CharField("numéro", max_length=16, validators=[phone_validator])
    account_name = models.CharField("nom du compte", max_length=100, help_text="Nom affiché par l'opérateur lors de l'envoi.")
    accepts_cdf = models.BooleanField("accepte les CDF", default=True)
    accepts_usd = models.BooleanField("accepte les USD", default=True)
    is_active = models.BooleanField("actif", default=True)
    position = models.PositiveSmallIntegerField("ordre d'affichage", default=0)

    class Meta:
        verbose_name = "numéro Mobile Money DSJPO"
        verbose_name_plural = "numéros Mobile Money DSJPO"
        ordering = ["position", "operator"]

    def __str__(self):
        return f"{self.get_operator_display()} — {self.number}"

    def accepts(self, currency):
        return self.accepts_cdf if currency == Currency.CDF else self.accepts_usd


class PaymentProof(models.Model):
    """Capture d'un paiement Mobile Money envoyée par le client, vérifiée par l'équipe."""

    class Status(models.TextChoices):
        SUBMITTED = "submitted", "En vérification"
        ACCEPTED = "accepted", "Acceptée"
        REJECTED = "rejected", "Refusée"

    payment = models.ForeignKey(Payment, verbose_name="paiement", related_name="proofs", on_delete=models.PROTECT)
    operator = models.CharField("opérateur", max_length=20, choices=MobileMoneyOperator.choices)
    transaction_reference = models.CharField("référence de transaction", max_length=60)
    sender_phone = models.CharField("numéro de l'expéditeur", max_length=16, blank=True, validators=[phone_validator])
    image = models.ImageField("capture", storage=private_storage, upload_to=proof_upload_path)
    status = models.CharField("statut", max_length=20, choices=Status.choices, default=Status.SUBMITTED)
    rejection_reason = models.CharField("motif du refus", max_length=255, blank=True)
    submitted_by = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="envoyée par", related_name="+", on_delete=models.PROTECT)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="vérifiée par", related_name="+", on_delete=models.SET_NULL, null=True, blank=True)
    reviewed_at = models.DateTimeField("vérifiée le", null=True, blank=True)
    created_at = models.DateTimeField("envoyée le", auto_now_add=True)

    class Meta:
        verbose_name = "preuve de paiement"
        verbose_name_plural = "preuves de paiement"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["operator", "transaction_reference"])]

    def __str__(self):
        return f"{self.get_operator_display()} {self.transaction_reference} ({self.get_status_display()})"

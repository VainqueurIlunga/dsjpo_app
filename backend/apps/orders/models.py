import secrets

from django.conf import settings
from django.db import models

from apps.core.models import TimeStampedModel
from apps.currency.models import Currency

REFERENCE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # sans 0/O, 1/I/L


def money_field(verbose_name):
    return models.DecimalField(verbose_name, max_digits=14, decimal_places=2, default=0)


class Order(TimeStampedModel):
    class Status(models.TextChoices):
        PENDING = "pending", "En attente de paiement"
        CONFIRMED = "confirmed", "Confirmée"
        PROCESSING = "processing", "En préparation"
        SHIPPED = "shipped", "En cours de livraison"
        READY_FOR_PICKUP = "ready_for_pickup", "Prête au retrait"
        DELIVERED = "delivered", "Livrée"
        CANCELLED = "cancelled", "Annulée"

    class PaymentStatus(models.TextChoices):
        UNPAID = "unpaid", "Non payée"
        PAID = "paid", "Payée"
        REFUND_DUE = "refund_due", "Remboursement à effectuer"
        REFUNDED = "refunded", "Remboursée"

    class DeliveryMethod(models.TextChoices):
        HOME = "home", "Livraison à domicile"
        PICKUP = "pickup", "Retrait en point de retrait"

    reference = models.CharField("numéro", max_length=20, unique=True, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="client", related_name="orders", on_delete=models.PROTECT
    )
    status = models.CharField("statut", max_length=20, choices=Status.choices, default=Status.PENDING)
    payment_status = models.CharField(
        "paiement", max_length=20, choices=PaymentStatus.choices, default=PaymentStatus.UNPAID
    )

    # Montants figés au moment de la commande (CDF = monnaie de référence).
    subtotal_cdf = money_field("sous-total (CDF)")
    discount_cdf = money_field("réduction (CDF)")
    shipping_fee_cdf = money_field("livraison (CDF)")
    total_cdf = money_field("total (CDF)")
    currency = models.CharField("monnaie de paiement", max_length=3, choices=Currency.choices, default=Currency.CDF)
    exchange_rate = models.DecimalField(
        "taux utilisé (1 USD = … CDF)", max_digits=12, decimal_places=4, null=True, blank=True
    )
    amount_due = money_field("montant à payer")

    # Livraison (copie : l'adresse du client peut changer ensuite).
    delivery_method = models.CharField("mode de livraison", max_length=10, choices=DeliveryMethod.choices)
    delivery_zone = models.ForeignKey(
        "shipping.DeliveryZone", verbose_name="zone", on_delete=models.SET_NULL, null=True, blank=True
    )
    pickup_point = models.ForeignKey(
        "shipping.PickupPoint", verbose_name="point de retrait", on_delete=models.SET_NULL, null=True, blank=True
    )
    recipient_name = models.CharField("destinataire", max_length=150)
    recipient_phone = models.CharField("téléphone", max_length=16)
    shipping_address = models.CharField("adresse", max_length=500, blank=True)
    shipping_landmark = models.CharField("point de repère", max_length=200, blank=True)
    delivery_latitude = models.DecimalField("latitude", max_digits=9, decimal_places=6, null=True, blank=True)
    delivery_longitude = models.DecimalField("longitude", max_digits=9, decimal_places=6, null=True, blank=True)
    customer_note = models.TextField("note du client", blank=True)

    expires_at = models.DateTimeField("à payer avant", null=True, blank=True)
    paid_at = models.DateTimeField("payée le", null=True, blank=True)
    delivered_at = models.DateTimeField("livrée le", null=True, blank=True)
    cancelled_at = models.DateTimeField("annulée le", null=True, blank=True)

    class Meta:
        verbose_name = "commande"
        verbose_name_plural = "commandes"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "expires_at"])]
        permissions = [("manage_refunds", "Peut marquer les commandes comme remboursées")]

    def __str__(self):
        return self.reference

    def save(self, *args, **kwargs):
        if not self.reference:
            self.reference = self.generate_reference()
        super().save(*args, **kwargs)

    @staticmethod
    def generate_reference():
        while True:
            reference = "DSJ-" + "".join(secrets.choice(REFERENCE_ALPHABET) for _ in range(8))
            if not Order.objects.filter(reference=reference).exists():
                return reference

    @property
    def map_url(self):
        from apps.shipping.models import map_url

        return map_url(self.delivery_latitude, self.delivery_longitude)

    @property
    def can_be_cancelled_by_customer(self):
        return (
            self.status in (self.Status.PENDING, self.Status.CONFIRMED)
            and self.payment_status == self.PaymentStatus.UNPAID
        )


class OrderItem(models.Model):
    order = models.ForeignKey(Order, related_name="items", on_delete=models.CASCADE)
    variant = models.ForeignKey(
        "catalog.ProductVariant", verbose_name="variante", on_delete=models.SET_NULL, null=True
    )
    product_name = models.CharField("produit", max_length=150)
    variant_label = models.CharField("variante", max_length=100, blank=True)
    sku = models.CharField("SKU", max_length=64)
    quantity = models.PositiveSmallIntegerField("quantité")
    original_unit_price_cdf = money_field("prix normal (CDF)")
    unit_price_cdf = money_field("prix payé (CDF)")
    line_total_cdf = money_field("total ligne (CDF)")

    class Meta:
        verbose_name = "article commandé"
        verbose_name_plural = "articles commandés"
        ordering = ["id"]

    def __str__(self):
        return f"{self.quantity} × {self.product_name} {self.variant_label}".strip()


class OrderStatusChange(models.Model):
    """Journal de chaque changement de statut (qui, quand, pourquoi)."""

    order = models.ForeignKey(Order, related_name="history", on_delete=models.CASCADE)
    from_status = models.CharField("ancien statut", max_length=20, choices=Order.Status.choices, blank=True)
    to_status = models.CharField("nouveau statut", max_length=20, choices=Order.Status.choices)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="par", on_delete=models.SET_NULL, null=True, blank=True
    )
    note = models.CharField("note", max_length=255, blank=True)
    created_at = models.DateTimeField("date", auto_now_add=True)

    class Meta:
        verbose_name = "changement de statut"
        verbose_name_plural = "historique des statuts"
        ordering = ["created_at", "id"]

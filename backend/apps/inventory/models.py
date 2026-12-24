from django.conf import settings
from django.db import models


class StockMovement(models.Model):
    """Historique immuable de chaque entrée ou sortie de stock."""

    class Reason(models.TextChoices):
        RESTOCK = "restock", "Réception de marchandise"
        SALE = "sale", "Vente"
        CANCELLATION = "cancellation", "Annulation de commande"
        RETURN = "return", "Retour client"
        ADJUSTMENT = "adjustment", "Ajustement d'inventaire"

    variant = models.ForeignKey(
        "catalog.ProductVariant", verbose_name="variante", related_name="stock_movements",
        on_delete=models.PROTECT,
    )
    delta = models.IntegerField("quantité", help_text="Positive pour une entrée, négative pour une sortie.")
    stock_after = models.PositiveIntegerField("stock après", editable=False)
    reason = models.CharField("motif", max_length=20, choices=Reason.choices)
    reference = models.CharField("référence", max_length=64, blank=True, help_text="Ex. : numéro de commande.")
    note = models.CharField("note", max_length=255, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="par", on_delete=models.SET_NULL,
        null=True, blank=True, editable=False,
    )
    created_at = models.DateTimeField("date", auto_now_add=True)

    class Meta:
        verbose_name = "mouvement de stock"
        verbose_name_plural = "mouvements de stock"
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"{self.delta:+d} × {self.variant} ({self.get_reason_display()})"

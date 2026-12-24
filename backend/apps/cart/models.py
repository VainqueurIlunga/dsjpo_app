from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.core.models import TimeStampedModel

MAX_QUANTITY_PER_LINE = 20


class Cart(TimeStampedModel):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, verbose_name="client", related_name="cart", on_delete=models.CASCADE
    )

    class Meta:
        verbose_name = "panier"
        verbose_name_plural = "paniers"

    def __str__(self):
        return f"Panier de {self.user}"


class CartItem(TimeStampedModel):
    cart = models.ForeignKey(Cart, related_name="items", on_delete=models.CASCADE)
    variant = models.ForeignKey("catalog.ProductVariant", verbose_name="variante", on_delete=models.CASCADE)
    quantity = models.PositiveSmallIntegerField(
        "quantité", validators=[MinValueValidator(1), MaxValueValidator(MAX_QUANTITY_PER_LINE)]
    )

    class Meta:
        verbose_name = "article"
        verbose_name_plural = "articles"
        ordering = ["created_at", "id"]
        constraints = [
            models.UniqueConstraint(fields=["cart", "variant"], name="unique_variant_per_cart"),
        ]

    def __str__(self):
        return f"{self.quantity} × {self.variant}"

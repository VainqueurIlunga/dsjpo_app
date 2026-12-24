from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

from apps.core.models import TimeStampedModel


class Currency(models.TextChoices):
    CDF = "CDF", "Franc congolais"
    USD = "USD", "Dollar américain"


class ExchangeRate(TimeStampedModel):
    """Taux de change : 1 USD = cdf_per_usd CDF, applicable à partir de effective_from.

    Les anciens taux sont conservés : chaque commande garde le taux utilisé.
    """

    cdf_per_usd = models.DecimalField(
        "1 USD = … CDF", max_digits=12, decimal_places=4,
        validators=[MinValueValidator(Decimal("0.0001"))],
    )
    effective_from = models.DateTimeField("applicable à partir du", default=timezone.now)
    note = models.CharField("note", max_length=200, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="saisi par", on_delete=models.SET_NULL,
        null=True, blank=True, editable=False,
    )

    class Meta:
        verbose_name = "taux de change"
        verbose_name_plural = "taux de change"
        ordering = ["-effective_from"]

    def __str__(self):
        return f"1 USD = {self.cdf_per_usd.normalize():f} CDF ({self.effective_from:%d/%m/%Y %H:%M})"

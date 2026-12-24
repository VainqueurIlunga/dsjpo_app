from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.core.models import TimeStampedModel


class ActiveQuerySet(models.QuerySet):
    def active(self, at=None):
        at = at or timezone.now()
        return self.filter(is_active=True, starts_at__lte=at).filter(Q(ends_at__isnull=True) | Q(ends_at__gt=at))


class PeriodMixin(models.Model):
    starts_at = models.DateTimeField("début", default=timezone.now)
    ends_at = models.DateTimeField("fin", null=True, blank=True, help_text="Laisser vide : sans date de fin.")
    is_active = models.BooleanField("active", default=True)

    objects = ActiveQuerySet.as_manager()

    class Meta:
        abstract = True

    def clean(self):
        super().clean()
        if self.ends_at and self.ends_at <= self.starts_at:
            raise ValidationError({"ends_at": "La fin doit être après le début."})


class CatalogPromotion(PeriodMixin, TimeStampedModel):
    """Remise automatique (prix barré) sur des produits et/ou des catégories."""

    name = models.CharField("nom", max_length=100, help_text="Ex. : Soldes de fin d'année.")
    percent_off = models.DecimalField(
        "remise (%)", max_digits=5, decimal_places=2,
        validators=[MinValueValidator(Decimal("1")), MaxValueValidator(Decimal("90"))],
    )
    products = models.ManyToManyField("catalog.Product", verbose_name="produits", blank=True)
    categories = models.ManyToManyField(
        "catalog.Category", verbose_name="catégories", blank=True,
        help_text="S'applique aussi aux sous-catégories.",
    )

    class Meta:
        verbose_name = "promotion catalogue"
        verbose_name_plural = "promotions catalogue"
        ordering = ["-starts_at"]

    def __str__(self):
        return f"{self.name} (-{self.percent_off.normalize():f} %)"


class Coupon(PeriodMixin, TimeStampedModel):
    class DiscountType(models.TextChoices):
        PERCENT = "percent", "Pourcentage"
        FIXED = "fixed", "Montant fixe (CDF)"

    code = models.CharField("code", max_length=40, unique=True, help_text="Saisi par le client, sans distinction de casse.")
    description = models.CharField("description", max_length=200, blank=True)
    discount_type = models.CharField("type de remise", max_length=10, choices=DiscountType.choices)
    value = models.DecimalField(
        "valeur", max_digits=14, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))],
        help_text="Pourcentage (ex. 10) ou montant en CDF.",
    )
    max_discount_cdf = models.DecimalField(
        "remise maximale (CDF)", max_digits=14, decimal_places=2, null=True, blank=True,
        help_text="Plafond pour une remise en pourcentage.",
    )
    min_subtotal_cdf = models.DecimalField("achat minimum (CDF)", max_digits=14, decimal_places=2, default=0)
    usage_limit = models.PositiveIntegerField("utilisations maximum", null=True, blank=True, help_text="Vide : illimité.")
    usage_limit_per_user = models.PositiveIntegerField(
        "utilisations par client", null=True, blank=True, default=1, help_text="Vide : illimité.",
    )

    class Meta:
        verbose_name = "code promo"
        verbose_name_plural = "codes promo"
        ordering = ["-created_at"]

    def __str__(self):
        return self.code

    def clean(self):
        super().clean()
        if self.discount_type == self.DiscountType.PERCENT and self.value and self.value > 90:
            raise ValidationError({"value": "Au maximum 90 %."})

    def save(self, *args, **kwargs):
        self.code = self.code.strip().upper()
        super().save(*args, **kwargs)


class CouponRedemption(models.Model):
    coupon = models.ForeignKey(Coupon, verbose_name="code", related_name="redemptions", on_delete=models.PROTECT)
    order = models.OneToOneField("orders.Order", verbose_name="commande", related_name="coupon_redemption", on_delete=models.CASCADE)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="client", on_delete=models.CASCADE)
    amount_cdf = models.DecimalField("remise accordée (CDF)", max_digits=14, decimal_places=2)
    created_at = models.DateTimeField("date", auto_now_add=True)

    class Meta:
        verbose_name = "utilisation de code promo"
        verbose_name_plural = "utilisations de codes promo"
        ordering = ["-created_at"]

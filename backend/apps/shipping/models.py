from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.accounts.models import phone_validator
from apps.core.models import TimeStampedModel


def map_url(latitude, longitude):
    """Lien ouvrant la position dans Google Maps (application ou navigateur du livreur)."""
    if latitude is None or longitude is None:
        return ""
    return f"https://www.google.com/maps/search/?api=1&query={latitude},{longitude}"


def latitude_field(verbose_name="latitude"):
    return models.DecimalField(
        verbose_name, max_digits=9, decimal_places=6, null=True, blank=True,
        validators=[MinValueValidator(-90), MaxValueValidator(90)],
    )


def longitude_field(verbose_name="longitude"):
    return models.DecimalField(
        verbose_name, max_digits=9, decimal_places=6, null=True, blank=True,
        validators=[MinValueValidator(-180), MaxValueValidator(180)],
    )


class DeliveryZone(TimeStampedModel):
    """Zone desservie (ex. Lubumbashi — Kampemba) avec ses frais et délais."""

    city = models.CharField("ville", max_length=80)
    name = models.CharField("commune / zone", max_length=80)
    fee = models.DecimalField(
        "frais de livraison (CDF)", max_digits=14, decimal_places=2,
        validators=[MinValueValidator(Decimal("0"))],
    )
    min_days = models.PositiveSmallIntegerField("délai minimum (jours)", default=1)
    max_days = models.PositiveSmallIntegerField("délai maximum (jours)", default=3)
    is_active = models.BooleanField("desservie", default=True)
    position = models.PositiveSmallIntegerField("ordre d'affichage", default=0)

    class Meta:
        verbose_name = "zone de livraison"
        verbose_name_plural = "zones de livraison"
        ordering = ["city", "position", "name"]
        constraints = [models.UniqueConstraint(fields=["city", "name"], name="unique_zone_per_city")]

    def __str__(self):
        return f"{self.city} — {self.name}"


class PickupPoint(TimeStampedModel):
    """Boutique ou point relais où le client retire sa commande gratuitement."""

    name = models.CharField("nom", max_length=100)
    city = models.CharField("ville", max_length=80)
    address = models.CharField("adresse", max_length=255)
    phone = models.CharField("téléphone", max_length=16, blank=True, validators=[phone_validator])
    opening_hours = models.CharField("horaires", max_length=150, blank=True)
    is_active = models.BooleanField("ouvert", default=True)

    class Meta:
        verbose_name = "point de retrait"
        verbose_name_plural = "points de retrait"
        ordering = ["city", "name"]

    def __str__(self):
        return f"{self.name} ({self.city})"


class Address(TimeStampedModel):
    """Adresse de livraison d'un client (carnet d'adresses)."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, related_name="addresses", on_delete=models.CASCADE)
    label = models.CharField("libellé", max_length=50, blank=True, help_text="Ex. : Maison, Bureau.")
    full_name = models.CharField("destinataire", max_length=150)
    phone = models.CharField("téléphone", max_length=16, validators=[phone_validator])
    zone = models.ForeignKey(DeliveryZone, verbose_name="zone", on_delete=models.PROTECT)
    neighborhood = models.CharField("quartier", max_length=100, blank=True)
    street = models.CharField("avenue / rue et numéro", max_length=200)
    landmark = models.CharField("point de repère", max_length=200, blank=True, help_text="Ex. : en face de l'église…")
    # Position GPS (facultative) : choisie sur la carte ou position actuelle du téléphone.
    latitude = latitude_field()
    longitude = longitude_field()
    is_default = models.BooleanField("adresse par défaut", default=False)

    class Meta:
        verbose_name = "adresse"
        verbose_name_plural = "adresses"
        ordering = ["-is_default", "-updated_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user"], condition=models.Q(is_default=True), name="one_default_address_per_user"
            ),
        ]

    def __str__(self):
        return f"{self.full_name}, {self.street}, {self.zone}"

    @property
    def map_url(self):
        return map_url(self.latitude, self.longitude)

    def as_text(self):
        parts = [self.street, self.neighborhood, self.zone.name, self.zone.city]
        return ", ".join(p for p in parts if p)

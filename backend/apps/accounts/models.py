from django.contrib.auth.models import AbstractUser
from django.core.validators import RegexValidator
from django.db import models

from .managers import UserManager

phone_validator = RegexValidator(
    regex=r"^\+[1-9]\d{7,14}$",
    message="Numéro au format international, par exemple +243812345678.",
)


class User(AbstractUser):
    """Compte DSJPO : client ou membre de l'équipe (is_staff)."""

    username = None
    email = models.EmailField("adresse e-mail", unique=True)
    phone = models.CharField(
        "téléphone", max_length=16, blank=True, validators=[phone_validator]
    )

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = UserManager()

    class Meta:
        verbose_name = "utilisateur"
        verbose_name_plural = "utilisateurs"
        ordering = ["-date_joined"]

    def save(self, *args, **kwargs):
        self.email = UserManager.normalize_email_address(self.email)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.email

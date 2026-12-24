from django.db import models


class TimeStampedModel(models.Model):
    """Ajoute les dates de création et de mise à jour à un modèle."""

    created_at = models.DateTimeField("créé le", auto_now_add=True)
    updated_at = models.DateTimeField("modifié le", auto_now=True)

    class Meta:
        abstract = True

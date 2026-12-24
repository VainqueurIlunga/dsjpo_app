from django.db import transaction

from .models import Address


@transaction.atomic
def create_address(user, data):
    """Ajoute une adresse ; la première devient l'adresse par défaut (API et site)."""
    mine = Address.objects.filter(user=user)
    make_default = bool(data.get("is_default")) or not mine.exists()
    if make_default:
        mine.update(is_default=False)
    return Address.objects.create(user=user, **{**data, "is_default": make_default})


def clear_other_defaults(user, keep_pk):
    """À appeler AVANT d'enregistrer une adresse par défaut (une seule autorisée par client)."""
    Address.objects.filter(user=user, is_default=True).exclude(pk=keep_pk).update(is_default=False)

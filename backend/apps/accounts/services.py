import secrets

from django.contrib.auth.forms import PasswordResetForm
from django.db import transaction
from rest_framework.exceptions import ValidationError
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

RESET_TEMPLATES = {
    "subject_template_name": "storefront/emails/password_reset_subject.txt",
    "email_template_name": "storefront/emails/password_reset.txt",
    "html_email_template_name": "storefront/emails/password_reset.html",
}


def revoke_sessions(user):
    """Révoque toutes les sessions de l'application mobile (jetons de rafraîchissement)."""
    for token in OutstandingToken.objects.filter(user=user):
        BlacklistedToken.objects.get_or_create(token=token)


def send_password_reset(request, email):
    """Envoie le lien de réinitialisation si un compte actif existe.

    Ne dit jamais si l'adresse est inscrite (pas de fuite d'information)."""
    form = PasswordResetForm(data={"email": (email or "").strip()})
    if form.is_valid():
        form.save(request=request, use_https=request.is_secure(), **RESET_TEMPLATES)


@transaction.atomic
def delete_account(user, password):
    """Suppression demandée par le client (exigence Google Play).

    Sans commande : le compte est supprimé. Avec des commandes : elles sont conservées
    (obligations comptables) et le compte est anonymisé et désactivé."""
    if user.is_staff or user.is_superuser:
        raise ValidationError({"detail": "Les comptes de l'équipe DSJPO se suppriment depuis l'administration."})
    if not user.check_password(password or ""):
        raise ValidationError({"password": "Mot de passe incorrect."})

    revoke_sessions(user)
    user.addresses.all().delete()
    if hasattr(user, "cart"):
        user.cart.delete()
    if not user.orders.exists():
        user.delete()
        return "deleted"

    user.email = f"supprime-{user.pk}-{secrets.token_hex(4)}@compte-supprime.invalid"
    user.first_name = user.last_name = user.phone = ""
    user.set_unusable_password()
    user.is_active = False
    user.save()
    return "anonymized"

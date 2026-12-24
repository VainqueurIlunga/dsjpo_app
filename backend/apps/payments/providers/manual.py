"""Mobile Money « manuel » : le client envoie l'argent sur un numéro DSJPO puis la capture
du paiement ; l'équipe la vérifie dans l'administration. Solution d'attente avant un
prestataire agréé (pawaPay, CinetPay…), qui demande les documents officiels de l'entreprise."""

from django.conf import settings
from rest_framework.exceptions import ValidationError

from apps.dashboard.templatetags.dsjpo_admin import format_amount

from .base import Initiation, PaymentProvider

CODE = "mobile_money"


def active_accounts(currency=None):
    from apps.payments.models import ManualPaymentAccount

    accounts = ManualPaymentAccount.objects.filter(is_active=True)
    if currency is not None:
        accounts = [a for a in accounts if a.accepts(currency)]
    return list(accounts)


class ManualMobileMoneyProvider(PaymentProvider):
    code = CODE
    label = "Mobile Money (M-Pesa, Airtel, Orange…)"
    description = "Envoyez le montant au numéro DSJPO, puis la capture du paiement."
    online = True  # la commande attend la vérification avant d'être confirmée
    requires_proof = True

    @property
    def currencies(self):
        # Proposé seulement si au moins un numéro accepte la monnaie.
        return tuple(c for c in ("CDF", "USD") if active_accounts(c))

    @property
    def timeout_minutes(self):
        return settings.MANUAL_PAYMENT_TIMEOUT_MINUTES

    def initiate(self, payment, request=None):
        accounts = active_accounts(payment.currency)
        if not accounts:
            raise ValidationError({"payment_method": "Aucun numéro Mobile Money n'est disponible pour cette monnaie."})
        numbers = "\n".join(f"• {a.get_operator_display()} : {a.number} ({a.account_name})" for a in accounts)
        return Initiation(
            instructions=(
                f"Envoyez {format_amount(payment.amount, payment.currency)} à l'un de ces numéros :\n{numbers}\n"
                f"Indiquez « {payment.order.reference} » en motif, puis envoyez la capture du paiement "
                "et la référence de transaction reçue par SMS."
            )
        )

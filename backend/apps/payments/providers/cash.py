from apps.dashboard.templatetags.dsjpo_admin import format_amount

from .base import Initiation, PaymentProvider


class CashOnDeliveryProvider(PaymentProvider):
    code = "cash_on_delivery"
    label = "Espèces à la livraison ou au retrait"
    description = "Vous payez en espèces au livreur ou en boutique."
    online = False

    def initiate(self, payment, request=None):
        return Initiation(
            instructions=f"Préparez {format_amount(payment.amount, payment.currency)} en espèces "
            f"pour la remise de la commande {payment.order.reference}."
        )

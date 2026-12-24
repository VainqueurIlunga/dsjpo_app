"""Interface commune à tous les prestataires de paiement.

Ajouter un prestataire (Flutterwave, Pesapal…) = écrire une sous-classe de
PaymentProvider et l'ajouter au réglage PAYMENT_PROVIDERS. Le reste du
système (commandes, statuts, remboursements) ne change pas.
"""

from dataclasses import dataclass, field
from decimal import Decimal


class InvalidNotification(Exception):
    """Notification rejetée (signature invalide, contenu illisible…)."""


@dataclass
class Initiation:
    checkout_url: str = ""
    instructions: str = ""
    provider_reference: str = ""


@dataclass
class Notification:
    payment_reference: str  # notre référence PAY-…
    status: str  # valeur de Payment.Status
    provider_reference: str = ""
    amount: Decimal | None = None
    currency: str | None = None
    failure_reason: str = ""
    raw: dict = field(default_factory=dict)


class PaymentProvider:
    code = ""
    label = ""
    description = ""
    currencies = ("CDF", "USD")
    # False : pas de paiement immédiat (espèces) → la commande est confirmée tout de suite.
    online = True

    def initiate(self, payment, request=None) -> Initiation:
        raise NotImplementedError

    def parse_notification(self, request) -> Notification:
        """Lit et AUTHENTIFIE une notification du prestataire (webhook)."""
        raise InvalidNotification("Ce moyen de paiement ne reçoit pas de notifications.")

    def confirm(self, notification, payment) -> Notification:
        """Revérifie le résultat auprès du prestataire avant d'y croire.

        Les vrais prestataires doivent interroger leur API ici : une
        notification ne suffit jamais à elle seule à valider un paiement."""
        return notification

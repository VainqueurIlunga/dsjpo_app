"""Faux prestataire pour le développement et les tests — jamais en production.

Il se comporte comme un vrai prestataire en ligne : la commande reste « en
attente de paiement » jusqu'à ce qu'une notification signée (HMAC-SHA256)
arrive sur /api/v1/payments/webhooks/sandbox/.
"""

import hashlib
import hmac
import json
from decimal import Decimal

from django.conf import settings

from .base import Initiation, InvalidNotification, Notification, PaymentProvider

SIGNATURE_HEADER = "X-Sandbox-Signature"


def sign(body: bytes) -> str:
    return hmac.new(settings.SANDBOX_PAYMENT_SECRET.encode(), body, hashlib.sha256).hexdigest()


class SandboxProvider(PaymentProvider):
    code = "sandbox"
    label = "Paiement de test (sandbox)"
    description = "Simule un paiement en ligne. Aucun argent réel."

    def initiate(self, payment, request=None):
        return Initiation(
            provider_reference=f"SBX-{payment.reference}",
            instructions="Simulez le résultat avec : python manage.py simulate_payment "
            f"{payment.reference} succeeded",
        )

    def parse_notification(self, request):
        body = request.body
        signature = request.headers.get(SIGNATURE_HEADER, "")
        if not hmac.compare_digest(signature, sign(body)):
            raise InvalidNotification("Signature invalide.")
        try:
            data = json.loads(body)
            return Notification(
                payment_reference=data["reference"],
                status=data["status"],
                provider_reference=data.get("provider_reference", ""),
                amount=Decimal(str(data["amount"])) if "amount" in data else None,
                currency=data.get("currency"),
                failure_reason=data.get("reason", ""),
                raw=data,
            )
        except (ValueError, KeyError) as exc:
            raise InvalidNotification(f"Contenu illisible : {exc}") from exc

import json

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.test import Client

from apps.payments.models import Payment
from apps.payments.providers.sandbox import SIGNATURE_HEADER, sign


class Command(BaseCommand):
    help = "Simule la notification du prestataire sandbox (développement uniquement)."

    def add_arguments(self, parser):
        parser.add_argument("reference", help="Référence PAY-…")
        parser.add_argument("status", choices=["succeeded", "failed", "cancelled"])

    def handle(self, reference, status, **options):
        if not any(p.endswith("SandboxProvider") for p in settings.PAYMENT_PROVIDERS):
            raise CommandError("Le prestataire sandbox n'est pas activé.")
        payment = Payment.objects.filter(reference=reference, provider="sandbox").first()
        if payment is None:
            raise CommandError("Paiement sandbox introuvable.")
        body = json.dumps({
            "reference": reference, "status": status,
            "amount": str(payment.amount), "currency": payment.currency,
        }).encode()
        response = Client().post(
            "/api/v1/payments/webhooks/sandbox/", body, content_type="application/json",
            headers={SIGNATURE_HEADER: sign(body)}, SERVER_NAME="localhost",
        )
        self.stdout.write(f"Réponse du webhook : {response.status_code} {response.content.decode()}")

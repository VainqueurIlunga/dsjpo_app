import json

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Payment, PaymentEvent
from .providers.manual import active_accounts
from .providers import all_providers, get_provider
from .providers.base import InvalidNotification
from .serializers import ManualPaymentAccountSerializer, PaymentMethodSerializer
from .services import apply_result

TAG = ["Paiements"]


class PaymentMethodListView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(
        tags=TAG, summary="Moyens de paiement disponibles",
        parameters=[OpenApiParameter("currency", OpenApiTypes.STR, enum=["CDF", "USD"])],
        responses=PaymentMethodSerializer(many=True),
    )
    def get(self, request):
        currency = (request.query_params.get("currency") or "").upper()
        methods = [
            {"code": p.code, "label": p.label, "description": p.description,
             "online": p.online, "currencies": list(p.currencies)}
            for p in all_providers().values()
            # Un moyen utilisable dans aucune monnaie (ex. aucun numéro Mobile Money) est masqué.
            if p.currencies and (not currency or currency in p.currencies)
        ]
        return Response(methods)


class WebhookView(APIView):
    """Reçoit les notifications des prestataires (appel serveur à serveur)."""

    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(tags=TAG, summary="Notification d'un prestataire (webhook)", request=None, responses={200: None})
    def post(self, request, provider):
        adapter = get_provider(provider)
        if adapter is None:
            return Response(status=status.HTTP_404_NOT_FOUND)
        try:
            payload = json.loads(request.body or b"{}")
        except ValueError:
            payload = {"raw": request.body.decode(errors="replace")[:5000]}
        event = PaymentEvent.objects.create(provider=provider, payload=payload)

        try:
            notification = adapter.parse_notification(request)
        except InvalidNotification as exc:
            event.error = str(exc)[:255]
            event.save()
            return Response({"detail": "Notification rejetée."}, status=status.HTTP_400_BAD_REQUEST)

        payment = Payment.objects.filter(reference=notification.payment_reference, provider=provider).first()
        if payment is None:
            event.error = "Paiement inconnu."
            event.save()
            return Response({"detail": "Paiement inconnu."}, status=status.HTTP_404_NOT_FOUND)

        notification = adapter.confirm(notification, payment)
        apply_result(
            payment.reference, notification.status, amount=notification.amount, currency=notification.currency,
            provider_reference=notification.provider_reference, reason=notification.failure_reason,
        )
        event.payment, event.accepted = payment, True
        event.save()
        return Response({"received": True})


class MobileMoneyAccountListView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(
        tags=TAG, summary="Numéros Mobile Money DSJPO (paiement avec capture)",
        parameters=[OpenApiParameter("currency", OpenApiTypes.STR, enum=["CDF", "USD"])],
        responses=ManualPaymentAccountSerializer(many=True),
    )
    def get(self, request):
        currency = (request.query_params.get("currency") or "").upper() or None
        return Response(ManualPaymentAccountSerializer(active_accounts(currency), many=True).data)

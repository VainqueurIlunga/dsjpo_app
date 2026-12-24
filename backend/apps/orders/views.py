from drf_spectacular.utils import extend_schema, extend_schema_view
from django.db import transaction
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.payments.manual import submit_proof
from apps.payments.serializers import PaymentProofSubmitSerializer, PayOrderSerializer
from rest_framework.parsers import FormParser, MultiPartParser
from apps.payments.services import start_payment, validate_method

from . import services
from .models import Order
from .serializers import (
    CheckoutSerializer,
    OrderDetailSerializer,
    OrderListSerializer,
    QuoteRequestSerializer,
    QuoteSerializer,
    quote_data,
)

TAG = ["Commandes"]


@extend_schema_view(
    list=extend_schema(tags=TAG, summary="Mes commandes"),
    retrieve=extend_schema(tags=TAG, summary="Détail et suivi d'une commande"),
)
class OrderViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsAuthenticated]
    lookup_field = "reference"

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):  # génération de la documentation
            return Order.objects.none()
        qs = Order.objects.filter(user=self.request.user).prefetch_related("items")
        if self.action != "list":
            qs = qs.prefetch_related("history", "payments")
        return qs

    def get_serializer_class(self):
        return OrderListSerializer if self.action == "list" else OrderDetailSerializer

    @extend_schema(
        tags=TAG, summary="Devis : montants exacts avant de commander",
        request=QuoteRequestSerializer, responses=QuoteSerializer,
    )
    @action(detail=False, methods=["post"])
    def preview(self, request):
        serializer = QuoteRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(quote_data(services.build_quote(request.user, serializer.validated_data)))

    @extend_schema(
        tags=TAG, summary="Passer commande (à partir du panier)",
        request=CheckoutSerializer, responses={201: OrderDetailSerializer},
    )
    @transaction.atomic
    def create(self, request):
        serializer = CheckoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        validate_method(data["payment_method"], data["currency"])
        # Commande + lancement du paiement : tout réussit ou rien n'est enregistré.
        order = services.place_order(request.user, data)
        start_payment(order, data["payment_method"], request)
        return Response(self.order_payload(order), status=status.HTTP_201_CREATED)

    def order_payload(self, order):
        order = self.get_queryset().get(pk=order.pk)
        return OrderDetailSerializer(order, context=self.get_serializer_context()).data

    @extend_schema(
        tags=TAG, summary="Payer (ou réessayer de payer) une commande en attente",
        request=PayOrderSerializer, responses=OrderDetailSerializer,
    )
    @action(detail=True, methods=["post"])
    def pay(self, request, reference=None):
        serializer = PayOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = self.get_object()
        start_payment(order, serializer.validated_data["payment_method"], request)
        return Response(self.order_payload(order))

    @extend_schema(tags=TAG, summary="Annuler ma commande", request=None, responses=OrderDetailSerializer)
    @action(detail=True, methods=["post"])
    def cancel(self, request, reference=None):
        order = services.cancel_by_customer(self.get_object(), request.user)
        return Response(self.order_payload(order))

    @extend_schema(
        tags=TAG, summary="Envoyer la capture d'un paiement Mobile Money",
        request={"multipart/form-data": PaymentProofSubmitSerializer}, responses=OrderDetailSerializer,
    )
    @action(detail=True, methods=["post"], url_path="payment-proof", parser_classes=[MultiPartParser, FormParser])
    def payment_proof(self, request, reference=None):
        serializer = PaymentProofSubmitSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        submit_proof(self.get_object(), request.user, **serializer.validated_data)
        return Response(self.order_payload(self.get_object()))

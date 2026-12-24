from django.db import transaction
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import generics, viewsets
from rest_framework.permissions import AllowAny, IsAuthenticated

from apps.currency.mixins import CURRENCY_PARAMETER, CurrencyMixin

from .models import Address, DeliveryZone, PickupPoint
from .serializers import AddressSerializer, DeliveryZoneSerializer, PickupPointSerializer
from .services import clear_other_defaults, create_address

TAG = ["Livraison"]


@extend_schema(tags=TAG, summary="Zones desservies et frais de livraison", parameters=[CURRENCY_PARAMETER])
class DeliveryZoneListView(CurrencyMixin, generics.ListAPIView):
    queryset = DeliveryZone.objects.filter(is_active=True)
    serializer_class = DeliveryZoneSerializer
    permission_classes = [AllowAny]
    pagination_class = None


@extend_schema(tags=TAG, summary="Points de retrait (gratuits)")
class PickupPointListView(generics.ListAPIView):
    queryset = PickupPoint.objects.filter(is_active=True)
    serializer_class = PickupPointSerializer
    permission_classes = [AllowAny]
    pagination_class = None


@extend_schema_view(
    list=extend_schema(tags=TAG, summary="Mes adresses"),
    retrieve=extend_schema(tags=TAG, summary="Détail d'une adresse"),
    create=extend_schema(tags=TAG, summary="Ajouter une adresse"),
    update=extend_schema(tags=TAG, summary="Modifier une adresse"),
    partial_update=extend_schema(tags=TAG, summary="Modifier partiellement une adresse"),
    destroy=extend_schema(tags=TAG, summary="Supprimer une adresse"),
)
class AddressViewSet(viewsets.ModelViewSet):
    serializer_class = AddressSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = None

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):  # génération de la documentation
            return Address.objects.none()
        return Address.objects.filter(user=self.request.user).select_related("zone")

    def perform_create(self, serializer):
        serializer.instance = create_address(self.request.user, serializer.validated_data)

    @transaction.atomic
    def perform_update(self, serializer):
        if serializer.validated_data.get("is_default"):
            clear_other_defaults(self.request.user, serializer.instance.pk)
        serializer.save()

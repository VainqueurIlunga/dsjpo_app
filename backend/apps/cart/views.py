from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.pricing import PriceCalculator
from apps.currency.mixins import CURRENCY_PARAMETER, CurrencyMixin

from . import services
from .models import CartItem
from .serializers import (
    AddItemSerializer,
    CartSerializer,
    MergeResultSerializer,
    MergeSerializer,
    UpdateItemSerializer,
)

TAG = ["Panier"]


class CartBaseView(CurrencyMixin, APIView):
    permission_classes = [IsAuthenticated]

    def get_serializer_context(self):
        return {"request": self.request, "prices": self.get_price_context(), "calculator": PriceCalculator()}

    def cart_data(self, cart=None):
        return services.cart_summary(cart or services.get_cart(self.request.user), self.get_serializer_context())

class CartView(CartBaseView):
    @extend_schema(tags=TAG, summary="Contenu du panier", parameters=[CURRENCY_PARAMETER], responses=CartSerializer)
    def get(self, request):
        return Response(self.cart_data())

    @extend_schema(tags=TAG, summary="Vider le panier", responses={204: None})
    def delete(self, request):
        services.get_cart(request.user).items.all().delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class CartItemsView(CartBaseView):
    @extend_schema(
        tags=TAG, summary="Ajouter un article", request=AddItemSerializer,
        parameters=[CURRENCY_PARAMETER], responses={201: CartSerializer},
    )
    def post(self, request):
        serializer = AddItemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        cart = services.get_cart(request.user)
        data = serializer.validated_data
        services.add_item(cart, data["variant"], data["quantity"])
        return Response(self.cart_data(cart), status=status.HTTP_201_CREATED)


class CartItemDetailView(CartBaseView):
    def get_item(self, pk):
        return get_object_or_404(CartItem, pk=pk, cart__user=self.request.user)

    @extend_schema(
        tags=TAG, summary="Changer la quantité", request=UpdateItemSerializer,
        parameters=[CURRENCY_PARAMETER], responses=CartSerializer,
    )
    def patch(self, request, pk):
        item = self.get_item(pk)
        serializer = UpdateItemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.set_quantity(item, serializer.validated_data["quantity"])
        return Response(self.cart_data())

    @extend_schema(tags=TAG, summary="Retirer un article", parameters=[CURRENCY_PARAMETER], responses=CartSerializer)
    def delete(self, request, pk):
        self.get_item(pk).delete()
        return Response(self.cart_data())


class CartMergeView(CartBaseView):
    @extend_schema(
        tags=TAG, summary="Fusionner le panier invité après connexion",
        request=MergeSerializer, parameters=[CURRENCY_PARAMETER], responses=MergeResultSerializer,
    )
    def post(self, request):
        serializer = MergeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        cart = services.get_cart(request.user)
        skipped = services.merge_items(cart, serializer.validated_data["items"])
        return Response({"cart": self.cart_data(cart), "skipped": skipped})

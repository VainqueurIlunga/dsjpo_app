from decimal import Decimal

from drf_spectacular.utils import extend_schema
from rest_framework import generics
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.cart.services import cart_items, get_cart
from apps.catalog.pricing import PriceCalculator
from apps.currency.mixins import CURRENCY_PARAMETER, CurrencyMixin

from .models import CatalogPromotion
from .serializers import CatalogPromotionSerializer, CouponCheckResultSerializer, CouponCheckSerializer
from .services import evaluate_coupon

TAG = ["Promotions"]


@extend_schema(tags=TAG, summary="Promotions en cours (bannières)")
class ActivePromotionListView(generics.ListAPIView):
    serializer_class = CatalogPromotionSerializer
    permission_classes = [AllowAny]
    pagination_class = None

    def get_queryset(self):
        return CatalogPromotion.objects.active()


class CouponCheckView(CurrencyMixin, APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "auth"  # limite les essais de codes au hasard

    @extend_schema(
        tags=TAG, summary="Vérifier un code promo sur mon panier",
        request=CouponCheckSerializer, parameters=[CURRENCY_PARAMETER], responses=CouponCheckResultSerializer,
    )
    def post(self, request):
        serializer = CouponCheckSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        calculator = PriceCalculator()
        items = cart_items(get_cart(request.user))
        subtotal = sum((calculator.price(i.variant).final * i.quantity for i in items), Decimal("0"))
        coupon, discount = evaluate_coupon(serializer.validated_data["code"], request.user, subtotal)
        return Response({
            "code": coupon.code,
            "description": coupon.description,
            "discount": self.get_price_context().money(discount),
        })

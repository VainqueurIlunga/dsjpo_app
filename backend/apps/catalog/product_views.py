from django.utils.functional import cached_property
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import generics, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny

from apps.currency.mixins import CURRENCY_PARAMETER, CurrencyMixin

from .filters import ProductFilterSerializer
from .models import Color, Size
from .pricing import PriceCalculator
from .queries import filter_products, sellable_products
from .product_serializers import (
    ColorSerializer,
    ProductDetailSerializer,
    ProductListSerializer,
    SizeSerializer,
)
from .showcase import ShowcaseSerializer, showcase_data
from .tree import CategoryTree

TAG = ["Catalogue — produits"]


@extend_schema_view(
    list=extend_schema(
        tags=TAG, summary="Rechercher des produits",
        parameters=[ProductFilterSerializer, CURRENCY_PARAMETER],
    ),
    retrieve=extend_schema(tags=TAG, summary="Fiche produit", parameters=[CURRENCY_PARAMETER]),
)
class ProductViewSet(CurrencyMixin, viewsets.ReadOnlyModelViewSet):
    permission_classes = [AllowAny]
    lookup_field = "slug"

    def get_serializer_class(self):
        return ProductDetailSerializer if self.action == "retrieve" else ProductListSerializer

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["tree"] = self.tree
        context["calculator"] = PriceCalculator()
        return context

    @cached_property
    def tree(self):
        return CategoryTree()

    def get_queryset(self):
        qs = sellable_products(self.tree)
        if self.action != "list":
            return qs
        filters = ProductFilterSerializer(data=self.request.query_params)
        filters.is_valid(raise_exception=True)
        return filter_products(qs, self.tree, filters.validated_data)

@extend_schema(tags=TAG, summary="Tailles disponibles (filtres)")
class SizeListView(generics.ListAPIView):
    queryset = Size.objects.all()
    serializer_class = SizeSerializer
    permission_classes = [AllowAny]
    pagination_class = None


@extend_schema(tags=TAG, summary="Couleurs disponibles (filtres)")
class ColorListView(generics.ListAPIView):
    queryset = Color.objects.all()
    serializer_class = ColorSerializer
    permission_classes = [AllowAny]
    pagination_class = None


@extend_schema(
    tags=TAG, summary="Vitrine 3D (looks, portant, apesanteur)", parameters=[CURRENCY_PARAMETER],
    responses=ShowcaseSerializer,
    description="Pièces mises en scène en 3D, avec leurs photos détourées (face et, si elle existe, dos). "
    "La fiche complète (tailles, variantes) se charge avec `GET /catalog/products/{slug}/`.",
)
class ShowcaseView(CurrencyMixin, APIView):
    permission_classes = [AllowAny]

    def get_serializer_context(self):
        return {"request": self.request, "prices": self.get_price_context(), "calculator": PriceCalculator()}

    def get(self, request):
        return Response(showcase_data(CategoryTree(), self.get_serializer_context()))

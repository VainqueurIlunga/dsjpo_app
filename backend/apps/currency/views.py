from drf_spectacular.utils import extend_schema
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .serializers import ExchangeRateSerializer
from .services import current_rate


@extend_schema(tags=["Monnaie"], summary="Taux de change USD → CDF en vigueur", responses=ExchangeRateSerializer)
@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def exchange_rate(request):
    return Response(ExchangeRateSerializer(current_rate()).data)

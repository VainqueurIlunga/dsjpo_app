from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.currency.models import ExchangeRate
from apps.currency.services import convert_from_cdf, current_rate

pytestmark = pytest.mark.django_db


def test_conversion_rounds_to_cents():
    ExchangeRate.objects.create(cdf_per_usd=Decimal("2850"))
    assert convert_from_cdf(Decimal("10000"), "USD") == Decimal("3.51")
    assert convert_from_cdf(Decimal("10000"), "CDF") == Decimal("10000.00")


def test_future_rate_is_not_used_before_its_date():
    ExchangeRate.objects.create(cdf_per_usd=Decimal("2800"), effective_from=timezone.now() - timedelta(days=1))
    ExchangeRate.objects.create(cdf_per_usd=Decimal("3000"), effective_from=timezone.now() + timedelta(days=1))
    assert current_rate().cdf_per_usd == Decimal("2800")


def test_rate_endpoint(api):
    assert api.get("/api/v1/currency/rate/").status_code == 503
    ExchangeRate.objects.create(cdf_per_usd=Decimal("2800"))
    assert api.get("/api/v1/currency/rate/").data["cdf_per_usd"] == "2800.0000"

"""Indicateurs du tableau de bord (quelques requêtes agrégées, aucune boucle sur les commandes)."""

from datetime import datetime, time, timedelta
from decimal import Decimal

from django.conf import settings
from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncDate
from django.urls import reverse
from django.utils import timezone

from apps.catalog.models import ProductVariant
from apps.orders.models import Order, OrderItem

S, P = Order.Status, Order.PaymentStatus
CHART_DAYS = 14


def _start_of(day):
    return timezone.make_aware(datetime.combine(day, time.min))


def sales_stats(today):
    paid = Order.objects.filter(payment_status=P.PAID)
    month_start = _start_of(today.replace(day=1))
    totals = paid.aggregate(
        today=Sum("total_cdf", filter=Q(paid_at__gte=_start_of(today))),
        month=Sum("total_cdf", filter=Q(paid_at__gte=month_start)),
        month_count=Count("pk", filter=Q(paid_at__gte=month_start)),
    )
    month_total = totals["month"] or Decimal("0")
    return {
        "revenue_today": totals["today"] or Decimal("0"),
        "revenue_month": month_total,
        "orders_month": totals["month_count"],
        "average_basket": month_total / totals["month_count"] if totals["month_count"] else Decimal("0"),
        "orders_today": Order.objects.filter(created_at__gte=_start_of(today)).exclude(status=S.CANCELLED).count(),
    }


def todo_stats():
    counts = Order.objects.aggregate(
        to_prepare=Count("pk", filter=Q(status=S.CONFIRMED)),
        preparing=Count("pk", filter=Q(status=S.PROCESSING)),
        out_for_delivery=Count("pk", filter=Q(status=S.SHIPPED)),
        ready_for_pickup=Count("pk", filter=Q(status=S.READY_FOR_PICKUP)),
        awaiting_payment=Count("pk", filter=Q(status=S.PENDING)),
        refunds_due=Count("pk", filter=Q(payment_status=P.REFUND_DUE)),
        cash_to_collect=Count("pk", filter=Q(status=S.DELIVERED, payment_status=P.UNPAID)),
    )
    from apps.payments.models import PaymentProof

    proofs = PaymentProof.objects.filter(status=PaymentProof.Status.SUBMITTED).count()
    url = reverse("admin:orders_order_changelist")
    proofs_url = reverse("admin:payments_paymentproof_changelist")
    return [
        {"label": "Paiements Mobile Money à vérifier", "count": proofs, "url": f"{proofs_url}?status__exact=submitted", "urgent": True},
        {"label": "À préparer", "count": counts["to_prepare"], "url": f"{url}?status__exact=confirmed", "urgent": True},
        {"label": "En préparation", "count": counts["preparing"], "url": f"{url}?status__exact=processing"},
        {"label": "En cours de livraison", "count": counts["out_for_delivery"], "url": f"{url}?status__exact=shipped"},
        {"label": "Prêtes au retrait", "count": counts["ready_for_pickup"], "url": f"{url}?status__exact=ready_for_pickup"},
        {"label": "En attente de paiement", "count": counts["awaiting_payment"], "url": f"{url}?status__exact=pending"},
        {"label": "Remboursements à effectuer", "count": counts["refunds_due"], "url": f"{url}?payment_status__exact=refund_due", "urgent": True},
        {"label": "Espèces à encaisser", "count": counts["cash_to_collect"], "url": f"{url}?status__exact=delivered&payment_status__exact=unpaid", "urgent": True},
    ]


def sales_chart(today):
    first_day = today - timedelta(days=CHART_DAYS - 1)
    rows = (
        Order.objects.filter(payment_status=P.PAID, paid_at__gte=_start_of(first_day))
        .annotate(day=TruncDate("paid_at", tzinfo=timezone.get_current_timezone()))
        .values("day")
        .annotate(total=Sum("total_cdf"))
    )
    by_day = {row["day"]: row["total"] for row in rows}
    days = [first_day + timedelta(days=i) for i in range(CHART_DAYS)]
    peak = max(by_day.values(), default=Decimal("0"))
    return [
        {
            "day": day,
            "total": by_day.get(day, Decimal("0")),
            "height": int(by_day.get(day, 0) * 100 / peak) if peak else 0,
        }
        for day in days
    ]


def top_products(today, limit=5):
    since = _start_of(today - timedelta(days=29))
    return list(
        OrderItem.objects.filter(order__payment_status=P.PAID, order__paid_at__gte=since)
        .values("product_name")
        .annotate(quantity=Sum("quantity"), revenue=Sum("line_total_cdf"))
        .order_by("-quantity")[:limit]
    )


def stock_stats(limit=8):
    threshold = settings.LOW_STOCK_THRESHOLD
    sellable = ProductVariant.objects.filter(is_active=True, product__is_active=True)
    return {
        "threshold": threshold,
        "out_of_stock": sellable.filter(stock=0).count(),
        "low_stock": sellable.filter(stock__gt=0, stock__lte=threshold).count(),
        "low_variants": list(
            sellable.filter(stock__lte=threshold)
            .select_related("product", "size", "color")
            .order_by("stock", "product__name")[:limit]
        ),
    }


def dashboard_context(request):
    user = request.user
    context = {}
    today = timezone.localdate()
    if user.has_perm("orders.view_order"):
        context.update(
            sales=sales_stats(today),
            todos=todo_stats(),
            chart=sales_chart(today),
            top_products=top_products(today),
            recent_orders=Order.objects.select_related("user").order_by("-created_at")[:8],
        )
    if user.has_perm("catalog.view_productvariant"):
        context["stock"] = stock_stats()
    return context

from django.urls import path

from . import views

app_name = "promotions"

urlpatterns = [
    path("", views.ActivePromotionListView.as_view(), name="active"),
    path("coupons/check/", views.CouponCheckView.as_view(), name="coupon-check"),
]

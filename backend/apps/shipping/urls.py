from django.urls import path
from rest_framework.routers import DefaultRouter

from . import views

app_name = "shipping"

router = DefaultRouter()
router.register("addresses", views.AddressViewSet, basename="address")

urlpatterns = [
    path("zones/", views.DeliveryZoneListView.as_view(), name="zones"),
    path("pickup-points/", views.PickupPointListView.as_view(), name="pickup-points"),
] + router.urls

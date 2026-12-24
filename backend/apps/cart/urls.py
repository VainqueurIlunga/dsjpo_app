from django.urls import path

from . import views

app_name = "cart"

urlpatterns = [
    path("", views.CartView.as_view(), name="cart"),
    path("items/", views.CartItemsView.as_view(), name="items"),
    path("items/<int:pk>/", views.CartItemDetailView.as_view(), name="item"),
    path("merge/", views.CartMergeView.as_view(), name="merge"),
]

from django.urls import path
from rest_framework.routers import DefaultRouter

from .product_views import ColorListView, ProductViewSet, ShowcaseView, SizeListView
from .views import CategoryViewSet

app_name = "catalog"

router = DefaultRouter(trailing_slash=True)
router.register("categories", CategoryViewSet, basename="category")
router.register("products", ProductViewSet, basename="product")

urlpatterns = [
    path("sizes/", SizeListView.as_view(), name="sizes"),
    path("colors/", ColorListView.as_view(), name="colors"),
    path("showcase/", ShowcaseView.as_view(), name="showcase"),
] + router.urls

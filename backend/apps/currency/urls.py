from django.urls import path

from .views import exchange_rate

app_name = "currency"
urlpatterns = [path("rate/", exchange_rate, name="rate")]

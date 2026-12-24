from django.urls import path

from . import views

app_name = "payments"

urlpatterns = [
    path("methods/", views.PaymentMethodListView.as_view(), name="methods"),
    path("mobile-money-accounts/", views.MobileMoneyAccountListView.as_view(), name="mobile-money-accounts"),
    path("webhooks/<slug:provider>/", views.WebhookView.as_view(), name="webhook"),
]

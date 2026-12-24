from django.contrib.auth.views import LogoutView
from django.views.generic import TemplateView
from django.urls import path

from . import views

app_name = "storefront"

urlpatterns = [
    path("", views.home, name="home"),
    path("boutique/", views.catalog, name="catalog"),
    path("boutique/<slug:slug>/", views.catalog, name="category"),
    path("produit/<slug:slug>/", views.product, name="product"),
    path("vitrine/", views.vitrine, name="vitrine"),
    path("panier/ajout-rapide/", views.quick_add, name="quick_add"),
    path("devise/", views.set_currency, name="currency"),
    path("panier/", views.cart, name="cart"),
    path("commande/", views.checkout, name="checkout"),
    path("compte/", views.account, name="account"),
    path("compte/commandes/<str:reference>/", views.order, name="order"),
    path("compte/adresses/nouvelle/", views.address_new, name="address_new"),
    path("compte/adresses/<int:pk>/supprimer/", views.address_delete, name="address_delete"),
    path("connexion/", views.SignInView.as_view(), name="login"),
    path("deconnexion/", LogoutView.as_view(next_page="storefront:home"), name="logout"),
    path("inscription/", views.register, name="register"),
    path("mot-de-passe/oublie/", views.ForgotPasswordView.as_view(), name="password_forgot"),
    path("mot-de-passe/envoye/", TemplateView.as_view(template_name="storefront/auth/password_sent.html"), name="password_sent"),
    path("mot-de-passe/nouveau/<uidb64>/<token>/", views.ResetPasswordView.as_view(), name="password_reset_confirm"),
    path("mot-de-passe/termine/", TemplateView.as_view(template_name="storefront/auth/password_done.html"), name="password_done"),
    path("compte/supprimer/", views.account_delete, name="account_delete"),
    # Pages publiques (Google Play demande l'adresse de la page de suppression de compte).
    path("suppression-du-compte/", TemplateView.as_view(template_name="storefront/legal/account_deletion.html"), name="account_deletion_info"),
    path("cgv/", TemplateView.as_view(template_name="storefront/legal/terms.html"), name="legal_terms"),
    path("confidentialite/", TemplateView.as_view(template_name="storefront/legal/privacy.html"), name="legal_privacy"),
    path("mentions-legales/", TemplateView.as_view(template_name="storefront/legal/notice.html"), name="legal_notice"),
]

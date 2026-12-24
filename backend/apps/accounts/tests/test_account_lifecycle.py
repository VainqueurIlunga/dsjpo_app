import re

import pytest
from django.core import mail
from django.test import Client
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.cart.services import add_item, get_cart
from apps.orders.models import Order
from apps.orders.services import place_order
from apps.shipping.models import Address
from conftest import PASSWORD

pytestmark = pytest.mark.django_db

RESET = "/api/v1/auth/password/reset/"
DELETE = "/api/v1/auth/me/delete/"


class TestPasswordReset:
    def test_api_sends_email_with_website_link(self, api, user):
        response = api.post(RESET, {"email": "AWA@example.com"})
        assert response.status_code == 202
        assert len(mail.outbox) == 1
        message = mail.outbox[0]
        assert message.subject == "Réinitialisation de votre mot de passe DSJPO"
        assert message.to == ["awa@example.com"]
        assert re.search(r"/mot-de-passe/nouveau/[^/]+/[^/]+/", message.body)
        assert message.alternatives  # version HTML

    def test_same_answer_for_unknown_email(self, api, user):
        known = api.post(RESET, {"email": "awa@example.com"}).data
        unknown = api.post(RESET, {"email": "personne@example.com"}).data
        assert known == unknown and len(mail.outbox) == 1

    def test_full_reset_on_website_revokes_app_sessions(self, api, user):
        login = api.post("/api/v1/auth/token/", {"email": user.email, "password": PASSWORD}).data
        api.post(RESET, {"email": user.email})
        link = re.search(r"https?://[^/]+(/mot-de-passe/nouveau/[^\s]+)", mail.outbox[0].body).group(1)

        web = Client()
        form_url = web.get(link).url  # Django remplace le jeton par « set-password »
        response = web.post(form_url, {"new_password1": "Nouveau-Depart-2027", "new_password2": "Nouveau-Depart-2027"})
        assert response.status_code == 302 and response.url == "/mot-de-passe/termine/"
        user.refresh_from_db()
        assert user.check_password("Nouveau-Depart-2027")
        assert APIClient().post("/api/v1/auth/token/refresh/", {"refresh": login["refresh"]}).status_code == 401

    def test_website_forgot_page(self, client, user):
        assert "Recevoir le lien" in client.get("/mot-de-passe/oublie/").content.decode()
        response = client.post("/mot-de-passe/oublie/", {"email": user.email})
        assert response.url == "/mot-de-passe/envoye/" and len(mail.outbox) == 1
        assert "Mot de passe oublié ?" in client.get("/connexion/").content.decode()


class TestDeleteAccount:
    def test_wrong_password_is_refused(self, auth_api, user):
        assert auth_api.post(DELETE, {"password": "faux"}).status_code == 400
        assert User.objects.filter(pk=user.pk).exists()

    def test_account_without_orders_is_really_deleted(self, auth_api, user, shipping):
        assert auth_api.post(DELETE, {"password": PASSWORD}).status_code == 204
        assert not User.objects.filter(pk=user.pk).exists()
        assert not Address.objects.exists()

    def test_account_with_orders_is_anonymized_and_orders_kept(self, auth_api, user, catalog, shipping):
        refresh = auth_api.refresh_token
        add_item(get_cart(user), catalog["chemise_m"].pk, 1)
        order = place_order(user, {"delivery_method": "home", "address": shipping["adresse"].pk})
        assert auth_api.post(DELETE, {"password": PASSWORD}).status_code == 204

        user.refresh_from_db()
        assert not user.is_active and not user.has_usable_password()
        assert user.email.endswith("@compte-supprime.invalid") and user.first_name == "" and user.phone == ""
        assert Order.objects.filter(pk=order.pk).exists() and not user.addresses.exists()
        assert APIClient().post("/api/v1/auth/token/", {"email": "awa@example.com", "password": PASSWORD}).status_code == 401
        assert APIClient().post("/api/v1/auth/token/refresh/", {"refresh": refresh}).status_code == 401
        # L'adresse e-mail est libérée : la personne peut recréer un compte plus tard.
        assert APIClient().post("/api/v1/auth/register/", {"email": "awa@example.com", "password": PASSWORD, "first_name": "A", "last_name": "B"}).status_code == 201

    def test_staff_cannot_self_delete(self, db):
        staff = User.objects.create_user(email="equipe@dsjpo.com", password=PASSWORD, is_staff=True)
        api = APIClient()
        api.force_authenticate(staff)
        assert api.post(DELETE, {"password": PASSWORD}).status_code == 400

    def test_website_deletion(self, user):
        web = Client()
        web.force_login(user)
        assert "Supprimer définitivement" in web.get("/compte/supprimer/").content.decode()
        web.post("/compte/supprimer/", {"password": PASSWORD})
        assert not User.objects.filter(pk=user.pk).exists()


@pytest.mark.parametrize("url,text", [
    ("/cgv/", "Conditions générales de vente"),
    ("/confidentialite/", "position GPS"),
    ("/mentions-legales/", "Mentions légales"),
    ("/suppression-du-compte/", "Supprimer mon compte"),
])
def test_public_legal_pages(client, url, text):
    response = client.get(url)
    assert response.status_code == 200 and text in response.content.decode()


def test_register_mentions_terms(client):
    assert "conditions générales de vente" in client.get("/inscription/").content.decode()


def test_sitemap_and_robots(client, catalog):
    sitemap = client.get("/sitemap.xml").content.decode()
    assert "/produit/robe-audace/" in sitemap and "/boutique/femme/" in sitemap and "/cgv/" in sitemap
    assert "/produit/prototype/" not in sitemap  # produit désactivé
    robots = client.get("/robots.txt").content.decode()
    assert "Disallow: /admin/" in robots and "Sitemap: http://testserver/sitemap.xml" in robots

import pytest

from apps.accounts.models import User
from conftest import PASSWORD

pytestmark = pytest.mark.django_db

REGISTER = "/api/v1/auth/register/"
LOGIN = "/api/v1/auth/token/"
REFRESH = "/api/v1/auth/token/refresh/"
LOGOUT = "/api/v1/auth/logout/"
ME = "/api/v1/auth/me/"
PASSWORD_URL = "/api/v1/auth/me/password/"


def register_payload(**overrides):
    data = {
        "email": "Grace@Example.com",
        "password": PASSWORD,
        "first_name": "Grâce",
        "last_name": "Kabila",
        "phone": "+243812345678",
    }
    data.update(overrides)
    return data


class TestRegister:
    def test_creates_account_and_returns_tokens(self, api):
        response = api.post(REGISTER, register_payload())

        assert response.status_code == 201
        assert response.data["user"]["email"] == "grace@example.com"
        assert set(response.data["tokens"]) == {"access", "refresh"}
        assert "password" not in response.data["user"]
        assert User.objects.get(email="grace@example.com").check_password(PASSWORD)

    def test_rejects_duplicate_email_whatever_the_case(self, api, user):
        response = api.post(REGISTER, register_payload(email="AWA@example.com"))
        assert response.status_code == 400
        assert response.data["email"] == ["Un compte existe déjà avec cette adresse e-mail."]

    def test_exact_duplicate_email_gets_the_same_clear_message(self, api, user):
        response = api.post(REGISTER, register_payload(email="awa@example.com"))
        assert response.data["email"] == ["Un compte existe déjà avec cette adresse e-mail."]

    def test_rejects_weak_password(self, api):
        response = api.post(REGISTER, register_payload(password="12345678"))
        assert response.status_code == 400

    def test_rejects_badly_formatted_phone(self, api):
        response = api.post(REGISTER, register_payload(phone="0812345678"))
        assert response.status_code == 400
        assert "phone" in response.data

    def test_cannot_register_as_staff(self, api):
        api.post(REGISTER, register_payload(is_staff=True, is_superuser=True))
        user = User.objects.get(email="grace@example.com")
        assert not user.is_staff and not user.is_superuser


class TestLogin:
    def test_login_is_case_insensitive(self, api, user):
        response = api.post(LOGIN, {"email": "AWA@Example.com", "password": PASSWORD})
        assert response.status_code == 200
        assert {"access", "refresh"} <= set(response.data)

    def test_wrong_password(self, api, user):
        response = api.post(LOGIN, {"email": user.email, "password": "mauvais"})
        assert response.status_code == 401

    def test_inactive_user_cannot_login(self, api, user):
        user.is_active = False
        user.save()
        response = api.post(LOGIN, {"email": user.email, "password": PASSWORD})
        assert response.status_code == 401


class TestProfile:
    def test_requires_authentication(self, api):
        assert api.get(ME).status_code == 401

    def test_read_profile(self, auth_api, user):
        response = auth_api.get(ME)
        assert response.status_code == 200
        assert response.data["email"] == user.email

    def test_update_profile_but_not_email(self, auth_api, user):
        response = auth_api.patch(ME, {"first_name": "Awa-Grâce", "email": "pirate@example.com"})
        assert response.status_code == 200
        user.refresh_from_db()
        assert user.first_name == "Awa-Grâce"
        assert user.email == "awa@example.com"


class TestTokens:
    def test_refresh_rotates_token(self, auth_api):
        response = auth_api.post(REFRESH, {"refresh": auth_api.refresh_token})
        assert response.status_code == 200
        assert response.data["refresh"] != auth_api.refresh_token
        # L'ancien jeton ne peut plus servir.
        assert auth_api.post(REFRESH, {"refresh": auth_api.refresh_token}).status_code == 401

    def test_logout_blacklists_refresh_token(self, auth_api):
        assert auth_api.post(LOGOUT, {"refresh": auth_api.refresh_token}).status_code == 200
        assert auth_api.post(REFRESH, {"refresh": auth_api.refresh_token}).status_code == 401


class TestChangePassword:
    NEW = "Nouveau-Depart-2026"

    def test_change_password_logs_out_other_devices(self, auth_api, api, user):
        response = auth_api.post(
            PASSWORD_URL, {"current_password": PASSWORD, "new_password": self.NEW}
        )
        assert response.status_code == 200
        user.refresh_from_db()
        assert user.check_password(self.NEW)
        # L'ancien jeton de rafraîchissement est révoqué, le nouveau fonctionne.
        assert api.post(REFRESH, {"refresh": auth_api.refresh_token}).status_code == 401
        assert api.post(REFRESH, {"refresh": response.data["refresh"]}).status_code == 200

    def test_wrong_current_password(self, auth_api):
        response = auth_api.post(
            PASSWORD_URL, {"current_password": "faux", "new_password": self.NEW}
        )
        assert response.status_code == 400

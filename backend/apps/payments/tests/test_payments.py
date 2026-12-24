import json

import pytest
from django.core.management import call_command

from apps.cart.services import add_item, get_cart
from apps.orders.models import Order
from apps.orders.services import change_status
from apps.payments.models import Payment, PaymentEvent
from apps.payments.providers.sandbox import SIGNATURE_HEADER, sign

pytestmark = pytest.mark.django_db

ORDERS = "/api/v1/orders/"
WEBHOOK = "/api/v1/payments/webhooks/sandbox/"


@pytest.fixture
def cart(user, catalog):
    add_item(get_cart(user), catalog["chemise_m"].pk, 2)  # 56 000 CDF


def checkout(api, shipping, method, **extra):
    data = {"delivery_method": "home", "address": shipping["adresse"].pk, "payment_method": method, **extra}
    return api.post(ORDERS, data, format="json")


def notify(api, payment, status="succeeded", secret_ok=True, **overrides):
    payload = {"reference": payment["reference"], "status": status,
               "amount": payment["amount"]["amount"], "currency": payment["amount"]["currency"], **overrides}
    body = json.dumps(payload).encode()
    signature = sign(body) if secret_ok else "0" * 64
    return api.generic("POST", WEBHOOK, body, content_type="application/json", headers={SIGNATURE_HEADER: signature})


def test_payment_methods_list(api):
    codes = [m["code"] for m in api.get("/api/v1/payments/methods/").data]
    assert codes == ["cash_on_delivery", "sandbox"]


def test_unknown_payment_method_is_refused_before_ordering(auth_api, cart, shipping):
    response = checkout(auth_api, shipping, "bitcoin")
    assert response.status_code == 400 and "payment_method" in response.data
    assert not Order.objects.exists()


class TestCashOnDelivery:
    def test_order_confirmed_immediately_but_unpaid(self, auth_api, cart, shipping):
        data = checkout(auth_api, shipping, "cash_on_delivery").data
        assert data["status"] == "confirmed" and data["payment_status"] == "unpaid"
        assert data["expires_at"] is None  # n'expire pas
        assert "61\u202f600\u202fCDF" in data["payments"][0]["instructions"]  # 56 000 + 5 600 de livraison

    def test_staff_confirms_cash_received(self, admin_client, auth_api, cart, shipping):
        reference = checkout(auth_api, shipping, "cash_on_delivery").data["payments"][0]["reference"]
        payment = Payment.objects.get(reference=reference)
        admin_client.post("/admin/payments/payment/", {"action": "confirm_cash_received", "_selected_action": [payment.pk]})
        payment.order.refresh_from_db()
        assert payment.order.payment_status == "paid" and payment.order.paid_at is not None


class TestOnlinePayment:
    def test_order_waits_for_payment_then_confirms(self, auth_api, api, cart, shipping):
        data = checkout(auth_api, shipping, "sandbox").data
        assert data["status"] == "pending"
        payment = data["payments"][0]

        assert notify(api, payment).status_code == 200
        order = auth_api.get(f"{ORDERS}{data['reference']}/").data
        assert order["status"] == "confirmed" and order["payment_status"] == "paid"
        assert order["payments"][0]["status"] == "succeeded"

    def test_usd_payment(self, auth_api, api, cart, shipping):
        payment = checkout(auth_api, shipping, "sandbox", currency="USD").data["payments"][0]
        assert payment["amount"] == {"amount": "22.00", "currency": "USD"}  # (56 000 + 5 600) / 2 800
        notify(api, payment)
        assert Order.objects.get().payment_status == "paid"

    def test_forged_signature_is_rejected_and_logged(self, auth_api, api, cart, shipping):
        payment = checkout(auth_api, shipping, "sandbox").data["payments"][0]
        assert notify(api, payment, secret_ok=False).status_code == 400
        assert Order.objects.get().payment_status == "unpaid"
        assert PaymentEvent.objects.get().error == "Signature invalide."

    def test_wrong_amount_does_not_pay_the_order(self, auth_api, api, cart, shipping):
        payment = checkout(auth_api, shipping, "sandbox").data["payments"][0]
        notify(api, payment, amount="100.00")
        assert Order.objects.get().payment_status == "unpaid"
        assert Payment.objects.get().status == "failed"

    def test_duplicate_notification_is_idempotent(self, auth_api, api, cart, shipping):
        payment = checkout(auth_api, shipping, "sandbox").data["payments"][0]
        notify(api, payment)
        notify(api, payment)
        order = Order.objects.get()
        assert order.payment_status == "paid"
        assert list(order.history.values_list("to_status", flat=True)) == ["pending", "confirmed"]

    def test_failed_payment_then_retry(self, auth_api, api, cart, shipping):
        data = checkout(auth_api, shipping, "sandbox").data
        notify(api, data["payments"][0], status="failed", reason="Solde insuffisant")
        assert Order.objects.get().status == "pending"

        retry = auth_api.post(f"{ORDERS}{data['reference']}/pay/", {"payment_method": "sandbox"}, format="json")
        assert retry.status_code == 200
        new_payment = retry.data["payments"][0]
        assert new_payment["reference"] != data["payments"][0]["reference"]
        notify(api, new_payment)
        assert Order.objects.get().payment_status == "paid"

    def test_new_attempt_cancels_previous_pending_one(self, auth_api, cart, shipping):
        data = checkout(auth_api, shipping, "sandbox").data
        auth_api.post(f"{ORDERS}{data['reference']}/pay/", {"payment_method": "sandbox"}, format="json")
        assert sorted(Payment.objects.values_list("status", flat=True)) == ["cancelled", "pending"]

    def test_cannot_pay_a_paid_order_again(self, auth_api, api, cart, shipping):
        data = checkout(auth_api, shipping, "sandbox").data
        notify(api, data["payments"][0])
        response = auth_api.post(f"{ORDERS}{data['reference']}/pay/", {"payment_method": "sandbox"}, format="json")
        assert response.status_code == 400

    def test_payment_after_cancellation_flags_refund(self, auth_api, api, cart, shipping):
        data = checkout(auth_api, shipping, "sandbox").data
        change_status(Order.objects.get(), Order.Status.CANCELLED, note="Délai dépassé")
        notify(api, data["payments"][0])
        order = Order.objects.get()
        assert order.status == "cancelled" and order.payment_status == "refund_due"

    def test_unknown_payment_reference(self, api):
        body = json.dumps({"reference": "PAY-INCONNU", "status": "succeeded"}).encode()
        response = api.generic("POST", WEBHOOK, body, content_type="application/json", headers={SIGNATURE_HEADER: sign(body)})
        assert response.status_code == 404

    def test_simulate_payment_command(self, auth_api, cart, shipping):
        reference = checkout(auth_api, shipping, "sandbox").data["payments"][0]["reference"]
        call_command("simulate_payment", reference, "succeeded", stdout=open("/dev/null", "w"))
        assert Order.objects.get().payment_status == "paid"


def test_sandbox_is_forbidden_in_production(monkeypatch):
    import importlib
    import sys

    from django.core.exceptions import ImproperlyConfigured

    monkeypatch.setenv("PAYMENT_PROVIDERS", "apps.payments.providers.sandbox.SandboxProvider")
    sys.modules.pop("config.settings.prod", None)
    sys.modules.pop("config.settings.base", None)
    with pytest.raises(ImproperlyConfigured):
        importlib.import_module("config.settings.prod")
    sys.modules.pop("config.settings.prod", None)
    sys.modules.pop("config.settings.base", None)


@pytest.mark.parametrize("url", ["/admin/payments/payment/", "/admin/payments/paymentevent/"])
def test_admin_pages_render(admin_client, url):
    assert admin_client.get(url).status_code == 200

import io
from datetime import timedelta

import pytest
from django.contrib.auth.models import Group
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import Client
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.cart.services import add_item, get_cart
from apps.orders.models import Order
from apps.orders.services import expire_pending_orders
from apps.payments.models import ManualPaymentAccount, PaymentProof

pytestmark = pytest.mark.django_db

ORDERS = "/api/v1/orders/"


def screenshot(name="capture.png", fmt="PNG"):
    buffer = io.BytesIO()
    Image.new("RGB", (60, 120), "#1240A0").save(buffer, fmt)
    return SimpleUploadedFile(name, buffer.getvalue(), content_type=f"image/{fmt.lower()}")


@pytest.fixture
def accounts(db):
    ManualPaymentAccount.objects.create(operator="mpesa", number="+243810000001", account_name="DSJPO SARL")
    ManualPaymentAccount.objects.create(operator="orange", number="+243890000002", account_name="DSJPO SARL", accepts_usd=False)


@pytest.fixture
def order(auth_api, user, catalog, shipping, accounts):
    add_item(get_cart(user), catalog["chemise_m"].pk, 1)
    response = auth_api.post(ORDERS, {"delivery_method": "home", "address": shipping["adresse"].pk, "payment_method": "mobile_money"}, format="json")
    assert response.status_code == 201, response.data
    return Order.objects.get(reference=response.data["reference"])


def send(api, order, reference="MP231118.1532.A12345", image=None, operator="mpesa"):
    return api.post(f"{ORDERS}{order.reference}/payment-proof/", {
        "operator": operator, "transaction_reference": reference, "image": image or screenshot(),
    }, format="multipart")


def test_method_only_offered_when_an_account_accepts_the_currency(api, accounts):
    assert "mobile_money" in [m["code"] for m in api.get("/api/v1/payments/methods/?currency=USD").data]
    ManualPaymentAccount.objects.update(accepts_usd=False)
    assert "mobile_money" not in [m["code"] for m in api.get("/api/v1/payments/methods/?currency=USD").data]
    assert len(api.get("/api/v1/payments/mobile-money-accounts/?currency=CDF").data) == 2


def test_order_waits_24h_and_shows_numbers(auth_api, order):
    data = auth_api.get(f"{ORDERS}{order.reference}/").data
    payment = data["payments"][0]
    assert data["status"] == "pending" and payment["requires_proof"] is True
    assert [a["number"] for a in payment["accounts"]] == ["+243810000001", "+243890000002"]
    assert order.reference in payment["instructions"]
    assert order.expires_at > timezone.now() + timedelta(hours=23)


def test_submit_then_accept_marks_order_paid(auth_api, order, admin_client):
    response = send(auth_api, order)
    assert response.status_code == 200
    proof = PaymentProof.objects.get()
    assert proof.transaction_reference == "MP231118.1532.A12345"
    order.refresh_from_db()
    assert order.expires_at is None  # pas d'expiration pendant la vérification
    assert expire_pending_orders(timezone.now() + timedelta(days=3)) == 0
    assert response.data["payments"][0]["latest_proof"]["status"] == "submitted"
    assert send(auth_api, order, "AUTRE").status_code == 400  # une seule preuve en vérification à la fois

    admin_client.post(f"/admin/payments/paymentproof/{proof.pk}/review/", {"decision": "accept"})
    order.refresh_from_db()
    assert order.payment_status == "paid" and order.status == "confirmed"
    proof.refresh_from_db()
    assert proof.status == "accepted" and proof.reviewed_by.is_superuser


def test_reject_requires_reason_then_customer_can_resend(auth_api, order, admin_client):
    send(auth_api, order)
    proof = PaymentProof.objects.get()
    admin_client.post(f"/admin/payments/paymentproof/{proof.pk}/review/", {"decision": "reject", "reason": ""})
    proof.refresh_from_db()
    assert proof.status == "submitted"  # motif obligatoire

    admin_client.post(f"/admin/payments/paymentproof/{proof.pk}/review/", {"decision": "reject", "reason": "Montant incomplet"})
    proof.refresh_from_db()
    order.refresh_from_db()
    assert proof.status == "rejected" and order.expires_at is not None
    latest = auth_api.get(f"{ORDERS}{order.reference}/").data["payments"][0]["latest_proof"]
    assert latest["rejection_reason"] == "Montant incomplet"
    assert send(auth_api, order, "MP-NOUVELLE-REF").status_code == 200


def test_reused_reference_is_refused(auth_api, user, order, catalog, shipping, accounts):
    send(auth_api, order, "ref 12345")
    add_item(get_cart(user), catalog["robe_s_noir"].pk, 1)
    other = auth_api.post(ORDERS, {"delivery_method": "home", "address": shipping["adresse"].pk, "payment_method": "mobile_money"}, format="json").data
    response = auth_api.post(f"{ORDERS}{other['reference']}/payment-proof/", {
        "operator": "mpesa", "transaction_reference": "REF12345", "image": screenshot(),
    }, format="multipart")
    assert response.status_code == 400 and "déjà été utilisée" in str(response.data)


def test_non_image_and_foreign_order_are_refused(auth_api, order):
    fake = SimpleUploadedFile("capture.png", b"%PDF-1.4 pas une image", content_type="image/png")
    assert send(auth_api, order, image=fake).status_code == 400

    intruder = User.objects.create_user(email="intrus@example.com", password="x")
    other_api = APIClient()
    other_api.force_authenticate(intruder)
    assert send(other_api, order).status_code == 404


def test_cash_orders_do_not_accept_proofs(auth_api, user, catalog, shipping, accounts):
    add_item(get_cart(user), catalog["chemise_m"].pk, 1)
    data = auth_api.post(ORDERS, {"delivery_method": "home", "address": shipping["adresse"].pk, "payment_method": "cash_on_delivery"}, format="json").data
    assert send(auth_api, Order.objects.get(reference=data["reference"])).status_code == 400


def test_screenshot_is_private(auth_api, order, admin_client, client, settings):
    send(auth_api, order)
    proof = PaymentProof.objects.get()
    assert str(settings.PRIVATE_MEDIA_ROOT) in proof.image.path
    assert not proof.image.path.startswith(str(settings.MEDIA_ROOT))
    with pytest.raises(ValueError):
        proof.image.url  # aucune adresse publique  # noqa: B018
    assert client.get(f"/media/{proof.image.name}").status_code == 404
    url = f"/admin/payments/paymentproof/{proof.pk}/image/"
    assert admin_client.get(url).status_code == 200
    assert client.get(url).status_code == 302  # visiteur renvoyé vers la connexion de l'administration


def test_accountant_can_review_but_preparer_cannot_see(auth_api, order):
    send(auth_api, order)
    proof = PaymentProof.objects.get()
    call_command("setup_roles", stdout=open("/dev/null", "w"))

    def member(role, email):
        staff = User.objects.create_user(email=email, password="x", is_staff=True)
        staff.groups.add(Group.objects.get(name=role))
        c = Client()
        c.force_login(staff)
        return c

    assert member("Préparation des commandes", "prep@dsjpo.com").get(f"/admin/payments/paymentproof/{proof.pk}/image/").status_code in (403, 404)
    accountant = member("Comptabilité", "compta@dsjpo.com")
    accountant.post(f"/admin/payments/paymentproof/{proof.pk}/review/", {"decision": "accept"})
    order.refresh_from_db()
    assert order.payment_status == "paid"


def test_website_upload(user, order):
    web = Client()
    web.force_login(user)
    page = web.get(f"/compte/commandes/{order.reference}/").content.decode()
    assert "+243810000001" in page and "Envoyer la preuve de paiement" in page
    web.post(f"/compte/commandes/{order.reference}/", {"action": "proof", "operator": "orange", "transaction_reference": "OM-998877", "image": screenshot()})
    assert PaymentProof.objects.get().operator == "orange"
    assert "en cours de vérification" in web.get(f"/compte/commandes/{order.reference}/").content.decode()


def test_dashboard_counts_proofs_to_check(auth_api, order, admin_client):
    send(auth_api, order)
    todos = {t["label"]: t["count"] for t in admin_client.get("/admin/").context["todos"]}
    assert todos["Paiements Mobile Money à vérifier"] == 1


@pytest.mark.parametrize("url", ["/admin/payments/paymentproof/", "/admin/payments/manualpaymentaccount/"])
def test_admin_lists_render(admin_client, url):
    assert admin_client.get(url).status_code == 200


def test_proof_change_page_renders(auth_api, order, admin_client):
    send(auth_api, order)
    proof = PaymentProof.objects.get()
    html = admin_client.get(f"/admin/payments/paymentproof/{proof.pk}/change/").content.decode()
    assert "Accepter : paiement reçu" in html and f"/admin/payments/paymentproof/{proof.pk}/image/" in html

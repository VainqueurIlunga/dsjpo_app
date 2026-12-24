from decimal import Decimal

import pytest
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.test import Client
from django.utils import timezone

from apps.accounts.models import User
from apps.cart.services import add_item, get_cart
from apps.dashboard.templatetags.dsjpo_admin import format_amount
from apps.orders import services
from apps.orders.models import Order
from apps.promotions.models import Coupon

pytestmark = pytest.mark.django_db


def place(user, catalog, shipping, variant="robe_s_noir", quantity=1):
    add_item(get_cart(user), catalog[variant].pk, quantity)
    return services.place_order(user, {"delivery_method": "home", "address": shipping["adresse"].pk})


def pay(order):
    Order.objects.filter(pk=order.pk).update(payment_status="paid", paid_at=timezone.now())
    return services.change_status(order, Order.Status.CONFIRMED)


def staff_client(role, email="equipe@dsjpo.com"):
    call_command("setup_roles", stdout=open("/dev/null", "w"))
    member = User.objects.create_user(email=email, password="x", is_staff=True)
    member.groups.add(Group.objects.get(name=role))
    client = Client()
    client.force_login(member)
    return client


def test_amount_formatting():
    assert format_amount(Decimal("1256000")) == "1 256 000 CDF"
    assert format_amount(Decimal("52.5"), "USD") == "52.50 USD"
    assert format_amount(None) == "—"


class TestDashboard:
    def test_index_shows_kpis_todos_chart_and_restock(self, admin_client, user, catalog, shipping):
        pay(place(user, catalog, shipping, quantity=2))  # 112 000 + 5 600 payés
        place(user, catalog, shipping, variant="chemise_m")  # en attente de paiement

        response = admin_client.get("/admin/")
        assert response.status_code == 200
        context = response.context
        assert context["sales"]["revenue_today"] == Decimal("117600")
        assert context["sales"]["orders_today"] == 2
        todos = {t["label"]: t["count"] for t in context["todos"]}
        assert todos["À préparer"] == 1 and todos["En attente de paiement"] == 1
        assert context["chart"][-1]["total"] == Decimal("117600") and context["chart"][-1]["height"] == 100
        assert context["top_products"][0]["product_name"] == "Robe Audace"
        # Robe M noir en rupture, robe S noir à 3 (= seuil) après la vente.
        low = {v.sku for v in context["stock"]["low_variants"]}
        assert {"ROBE-AUDACE-M-NOIR", "ROBE-AUDACE-S-NOIR"} <= low

        html = response.content.decode()
        assert "117 600 CDF" in html
        assert "dsjpo-wordmark" in html and "dashboard/admin.css" in html

    def test_empty_dashboard_renders(self, admin_client):
        response = admin_client.get("/admin/")
        assert response.status_code == 200
        assert "Aucune commande" in response.content.decode()

    def test_catalog_team_does_not_see_sales(self):
        client = staff_client("Catalogue et promotions")
        response = client.get("/admin/")
        assert response.status_code == 200
        assert "sales" not in response.context and "stock" in response.context

    def test_login_page_is_branded(self):
        html = Client().get("/admin/login/").content.decode()
        assert "De rien, je suis partie, j’ai osé." in html


class TestOrderAdmin:
    def test_status_buttons_follow_the_workflow(self, admin_client, user, catalog, shipping):
        order = pay(place(user, catalog, shipping))
        html = admin_client.get(f"/admin/orders/order/{order.pk}/change/").content.decode()
        assert "Passer en préparation" in html and "Prête au retrait" not in html

        url = f"/admin/orders/order/{order.pk}/status/"
        assert admin_client.post(f"{url}processing/").status_code == 302
        assert admin_client.post(f"{url}shipped/").status_code == 302
        order.refresh_from_db()
        assert order.status == "shipped"
        assert order.history.last().changed_by.is_superuser

    def test_impossible_status_is_refused(self, admin_client, user, catalog, shipping):
        order = place(user, catalog, shipping)
        admin_client.post(f"/admin/orders/order/{order.pk}/status/delivered/")
        order.refresh_from_db()
        assert order.status == "pending"

    def test_status_change_requires_post(self, admin_client, user, catalog, shipping):
        order = pay(place(user, catalog, shipping))
        assert admin_client.get(f"/admin/orders/order/{order.pk}/status/processing/").status_code == 405

    def test_delivery_slip(self, admin_client, user, catalog, shipping):
        order = place(user, catalog, shipping)
        html = admin_client.get(f"/admin/orders/order/{order.pk}/slip/").content.decode()
        assert order.reference in html and "Face à la pharmacie" in html and "61 600 CDF" in html

    def test_csv_export(self, admin_client, user, catalog, shipping):
        order = place(user, catalog, shipping)
        response = admin_client.post("/admin/orders/order/", {"action": "export_csv", "_selected_action": [order.pk]})
        content = response.content.decode("utf-8-sig")
        assert response["Content-Type"].startswith("text/csv")
        assert content.splitlines()[0].startswith("Numéro;Date;")
        assert order.reference in content

    def test_to_handle_filter(self, admin_client, user, catalog, shipping):
        paid = pay(place(user, catalog, shipping))
        place(user, catalog, shipping, variant="chemise_m")
        response = admin_client.get("/admin/orders/order/?todo=prepare")
        assert [o.pk for o in response.context["cl"].result_list] == [paid.pk]


class TestRoles:
    def test_setup_roles_is_idempotent(self):
        call_command("setup_roles", stdout=open("/dev/null", "w"))
        call_command("setup_roles", stdout=open("/dev/null", "w"))
        assert Group.objects.count() == 4

    def test_order_preparer_can_move_orders_but_not_touch_promotions(self, user, catalog, shipping):
        client = staff_client("Préparation des commandes")
        order = pay(place(user, catalog, shipping))
        assert client.get("/admin/orders/order/").status_code == 200
        client.post(f"/admin/orders/order/{order.pk}/status/processing/")
        order.refresh_from_db()
        assert order.status == "processing"
        assert client.get("/admin/promotions/coupon/").status_code == 403
        assert client.get("/admin/accounts/user/").status_code == 403

    def test_accountant_reads_orders_but_cannot_change_status(self, user, catalog, shipping):
        client = staff_client("Comptabilité")
        order = pay(place(user, catalog, shipping))
        assert client.get(f"/admin/orders/order/{order.pk}/change/").status_code == 200
        client.post(f"/admin/orders/order/{order.pk}/status/processing/")
        order.refresh_from_db()
        assert order.status == "confirmed"

    def test_only_accountant_and_manager_mark_refunds(self, user, catalog, shipping):
        order = pay(place(user, catalog, shipping))
        services.change_status(order, Order.Status.CANCELLED)
        payload = {"action": "mark_refunded", "_selected_action": [order.pk]}

        staff_client("Préparation des commandes", "prep@dsjpo.com").post("/admin/orders/order/", payload)
        order.refresh_from_db()
        assert order.payment_status == "refund_due"

        staff_client("Comptabilité", "compta@dsjpo.com").post("/admin/orders/order/", payload)
        order.refresh_from_db()
        assert order.payment_status == "refunded"

    def test_no_role_can_edit_accounts(self):
        call_command("setup_roles", stdout=open("/dev/null", "w"))
        for group in Group.objects.all():
            assert not group.permissions.filter(codename__in=["change_user", "add_user", "delete_user"]).exists()


class TestListsAndFilters:
    def test_stock_state_filter_and_restock_link(self, admin_client, catalog):
        response = admin_client.get("/admin/catalog/productvariant/?stock_state=out")
        assert [v.sku for v in response.context["cl"].result_list] == ["ROBE-AUDACE-M-NOIR"]
        assert "reason=restock" in response.content.decode()

    def test_restock_form_is_prefilled(self, admin_client, catalog):
        variant = catalog["robe_m_noir"]
        response = admin_client.get(f"/admin/inventory/stockmovement/add/?variant={variant.pk}&reason=restock")
        form = response.context["adminform"].form
        assert str(form.initial["variant"]) == str(variant.pk) and form.initial["reason"] == "restock"

    def test_customer_list_shows_orders_and_total_paid(self, admin_client, user, catalog, shipping):
        pay(place(user, catalog, shipping))
        response = admin_client.get("/admin/accounts/user/?type=clients")
        html = response.content.decode()
        assert user.email in html and "61 600 CDF" in html


ADMIN_PAGES = [
    "/admin/", "/admin/orders/order/", "/admin/payments/payment/", "/admin/catalog/product/",
    "/admin/catalog/productvariant/", "/admin/catalog/category/", "/admin/inventory/stockmovement/",
    "/admin/promotions/coupon/", "/admin/shipping/deliveryzone/", "/admin/accounts/user/",
    "/admin/currency/exchangerate/", "/admin/cart/cart/", "/admin/auth/group/",
]


@pytest.mark.parametrize("url", ADMIN_PAGES)
def test_every_admin_page_renders_with_data(admin_client, user, catalog, shipping, url):
    pay(place(user, catalog, shipping))
    Coupon.objects.create(code="TEST", discount_type="fixed", value=1000)
    assert admin_client.get(url).status_code == 200

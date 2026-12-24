from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand
from django.db.models import Q

BUSINESS_APPS = ["catalog", "inventory", "orders", "payments", "promotions", "shipping", "currency"]

# Rôle → (applications avec tous les droits, droits supplémentaires « app.codename »)
ROLES = {
    "Gérant": (
        BUSINESS_APPS,
        ["accounts.view_user", "cart.view_cart", "cart.view_cartitem"],
    ),
    "Préparation des commandes": (
        [],
        [
            "orders.view_order", "orders.change_order", "orders.view_orderitem", "orders.view_orderstatuschange",
            "catalog.view_product", "catalog.view_productvariant", "catalog.view_productimage",
            "inventory.view_stockmovement", "inventory.add_stockmovement",
            "shipping.view_deliveryzone", "shipping.view_pickuppoint", "shipping.view_address",
            "payments.view_payment",
        ],
    ),
    "Catalogue et promotions": (
        ["catalog", "promotions"],
        ["inventory.view_stockmovement", "inventory.add_stockmovement", "currency.view_exchangerate"],
    ),
    "Comptabilité": (
        [],
        [
            "orders.view_order", "orders.view_orderitem", "orders.view_orderstatuschange", "orders.manage_refunds",
            "payments.view_payment", "payments.change_payment", "payments.view_paymentevent",
            "payments.view_paymentproof", "payments.change_paymentproof", "payments.view_manualpaymentaccount",
            "currency.view_exchangerate", "currency.add_exchangerate",
            "promotions.view_coupon", "promotions.view_couponredemption", "promotions.view_catalogpromotion",
            "inventory.view_stockmovement", "catalog.view_product", "catalog.view_productvariant",
            "accounts.view_user",
        ],
    ),
}


class Command(BaseCommand):
    help = "Crée ou met à jour les rôles de l'équipe DSJPO (relançable sans risque)."

    def handle(self, *args, **options):
        for name, (full_apps, extra) in ROLES.items():
            query = Q(content_type__app_label__in=full_apps)
            for perm in extra:
                app_label, codename = perm.split(".")
                query |= Q(content_type__app_label=app_label, codename=codename)
            permissions = Permission.objects.filter(query)
            missing = {p for p in extra} - {f"{p.content_type.app_label}.{p.codename}" for p in permissions}
            if missing:
                self.stderr.write(self.style.WARNING(f"{name} : droits introuvables {sorted(missing)}"))
            group, _ = Group.objects.get_or_create(name=name)
            group.permissions.set(permissions)
            self.stdout.write(f"{name} : {permissions.count()} droits")
        self.stdout.write(self.style.SUCCESS(
            "Rôles à jour. Pour donner un rôle : Comptes › Utilisateurs › cocher « Statut équipe » et choisir le groupe."
        ))

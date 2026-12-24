from django.core.management.base import BaseCommand

from apps.orders.services import expire_pending_orders


class Command(BaseCommand):
    help = "Annule les commandes non payées dont le délai est dépassé (à lancer toutes les 5 minutes)."

    def handle(self, *args, **options):
        count = expire_pending_orders()
        self.stdout.write(self.style.SUCCESS(f"{count} commande(s) expirée(s) annulée(s)."))

from django.contrib import admin

from .stats import dashboard_context

# Ordre des rubriques : d'abord l'activité quotidienne, puis la configuration.
APP_ORDER = [
    "orders", "payments", "catalog", "inventory", "promotions",
    "shipping", "accounts", "cart", "currency", "auth", "token_blacklist",
]


class DsjpoAdminSite(admin.AdminSite):
    site_header = "DSJPO"
    site_title = "Administration DSJPO"
    index_title = "Tableau de bord"
    site_url = "/"  # lien « Voir le site »

    def get_app_list(self, request, app_label=None):
        apps = super().get_app_list(request, app_label)
        rank = {label: i for i, label in enumerate(APP_ORDER)}
        return sorted(apps, key=lambda app: rank.get(app["app_label"], len(rank)))

    def index(self, request, extra_context=None):
        extra_context = {**(extra_context or {}), **dashboard_context(request)}
        return super().index(request, extra_context)

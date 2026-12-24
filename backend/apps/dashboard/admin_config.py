from django.contrib.admin.apps import AdminConfig


class DsjpoAdminConfig(AdminConfig):
    """Remplace django.contrib.admin pour utiliser le site d'administration DSJPO."""

    default_site = "apps.dashboard.sites.DsjpoAdminSite"

from functools import lru_cache

from django.conf import settings
from django.utils.module_loading import import_string


@lru_cache(maxsize=8)
def _load(paths):
    providers = [import_string(path)() for path in paths]
    return {provider.code: provider for provider in providers}


def all_providers():
    """Prestataires activés par le réglage PAYMENT_PROVIDERS, indexés par code."""
    return _load(tuple(settings.PAYMENT_PROVIDERS))


def get_provider(code):
    return all_providers().get(code)

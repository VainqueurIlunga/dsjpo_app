"""Réglages utilisés par pytest."""

from .base import *  # noqa: F403

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]  # tests rapides
REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"] = {"auth": "1000/min"}  # noqa: F405
PAYMENT_PROVIDERS = [
    "apps.payments.providers.cash.CashOnDeliveryProvider",
    "apps.payments.providers.manual.ManualMobileMoneyProvider",
    "apps.payments.providers.sandbox.SandboxProvider",
]
SANDBOX_PAYMENT_SECRET = "test-sandbox-secret"

import tempfile  # noqa: E402

PRIVATE_MEDIA_ROOT = tempfile.mkdtemp(prefix="dsjpo-private-")
MEDIA_ROOT = tempfile.mkdtemp(prefix="dsjpo-media-")

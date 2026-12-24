"""Réglages de développement local."""

from .base import *  # noqa: F403

DEBUG = True
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "10.0.2.2"]  # 10.0.2.2 = émulateur Android
CORS_ALLOWED_ORIGINS = ["http://localhost:3000", "http://127.0.0.1:3000"]

PAYMENT_PROVIDERS = [*PAYMENT_PROVIDERS, "apps.payments.providers.sandbox.SandboxProvider"]  # noqa: F405
SANDBOX_PAYMENT_SECRET = SANDBOX_PAYMENT_SECRET or "dev-sandbox-secret"  # noqa: F405

REST_FRAMEWORK["DEFAULT_RENDERER_CLASSES"] = [  # noqa: F405
    "rest_framework.renderers.JSONRenderer",
    "rest_framework.renderers.BrowsableAPIRenderer",
]

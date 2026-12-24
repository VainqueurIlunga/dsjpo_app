"""Réglages de production (Render ou autre hébergeur) : tout vient des variables d'environnement."""

from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F403
from .base import env

DEBUG = False

# Fichiers statiques servis (compressés, mis en cache) par WhiteNoise.
MIDDLEWARE = [MIDDLEWARE[0], "whitenoise.middleware.WhiteNoiseMiddleware", *MIDDLEWARE[1:]]  # noqa: F405

# Render fournit l'adresse publique du service dans RENDER_EXTERNAL_HOSTNAME.
_render_host = env("RENDER_EXTERNAL_HOSTNAME", default="")
if _render_host:
    ALLOWED_HOSTS = [*ALLOWED_HOSTS, _render_host]  # noqa: F405
CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS", default=[]) + ([f"https://{_render_host}"] if _render_host else [])
if not ALLOWED_HOSTS:  # noqa: F405
    raise ImproperlyConfigured("DJANGO_ALLOWED_HOSTS (ou RENDER_EXTERNAL_HOSTNAME) doit être défini en production.")

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = env.bool("SECURE_SSL_REDIRECT", default=True)
SECURE_REDIRECT_EXEMPT = [r"^api/health/$"]  # contrôle de santé de l'hébergeur
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = env.int("SECURE_HSTS_SECONDS", default=60 * 60 * 24 * 30)
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"

# --- Fichiers ------------------------------------------------------------------
# Le disque d'un service Render est effacé à chaque déploiement : les photos et les
# captures de paiement doivent aller sur un stockage durable (S3 / Cloudflare R2),
# ou sur un disque persistant Render monté sur MEDIA_ROOT et PRIVATE_MEDIA_ROOT.

AWS_STORAGE_BUCKET_NAME = env("AWS_STORAGE_BUCKET_NAME", default="")
STORAGES = {
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
}
if AWS_STORAGE_BUCKET_NAME:
    AWS_ACCESS_KEY_ID = env("AWS_ACCESS_KEY_ID")
    AWS_SECRET_ACCESS_KEY = env("AWS_SECRET_ACCESS_KEY")
    AWS_S3_ENDPOINT_URL = env("AWS_S3_ENDPOINT_URL", default=None)  # ex. https://<compte>.r2.cloudflarestorage.com
    AWS_S3_REGION_NAME = env("AWS_S3_REGION_NAME", default="auto")
    AWS_S3_CUSTOM_DOMAIN = env("AWS_S3_CUSTOM_DOMAIN", default=None)  # domaine public des photos (ex. R2)
    AWS_QUERYSTRING_AUTH = AWS_S3_CUSTOM_DOMAIN is None  # liens signés si le bucket n'est pas public
    AWS_S3_FILE_OVERWRITE = False
    STORAGES["default"] = {"BACKEND": "storages.backends.s3.S3Storage"}
    PRIVATE_STORAGE_BUCKET_NAME = env("PRIVATE_STORAGE_BUCKET_NAME")
elif not (env("MEDIA_ROOT", default="") and SERVE_MEDIA):  # noqa: F405
    raise ImproperlyConfigured(
        "Stockage des fichiers non configuré : définissez AWS_STORAGE_BUCKET_NAME (S3 / R2), "
        "ou MEDIA_ROOT et PRIVATE_MEDIA_ROOT sur un disque persistant avec SERVE_MEDIA=True."
    )
else:
    MEDIA_ROOT = env.path("MEDIA_ROOT")

if not env("EMAIL_URL", default=""):
    raise ImproperlyConfigured(
        "EMAIL_URL doit être défini en production (envoi des e-mails « mot de passe oublié »), "
        "ex. smtp+tls://identifiant:motdepasse@smtp-relay.brevo.com:587"
    )

if any("sandbox" in path.lower() for path in PAYMENT_PROVIDERS):  # noqa: F405
    raise ImproperlyConfigured("Le prestataire de paiement sandbox ne doit jamais être activé en production.")

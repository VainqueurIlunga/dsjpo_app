"""Réglages communs à tous les environnements DSJPO."""

from datetime import timedelta
from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env()
environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY = env("DJANGO_SECRET_KEY")
DEBUG = env.bool("DJANGO_DEBUG", default=False)
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=[])

# --- Applications --------------------------------------------------------

DJANGO_APPS = [
    "apps.dashboard",  # avant l'admin : ses gabarits remplacent ceux de Django
    "apps.dashboard.admin_config.DsjpoAdminConfig",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.sitemaps",
]

THIRD_PARTY_APPS = [
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "drf_spectacular",
    "corsheaders",
]

LOCAL_APPS = [
    "apps.core",
    "apps.accounts",
    "apps.currency",
    "apps.catalog",
    "apps.inventory",
    "apps.cart",
    "apps.shipping",
    "apps.orders",
    "apps.payments",
    "apps.promotions",
    "apps.storefront",
]

INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apps.storefront.context_processors.storefront",
            ],
        },
    },
]

# --- Base de données -----------------------------------------------------

DATABASES = {"default": env.db("DATABASE_URL")}
DATABASES["default"]["ATOMIC_REQUESTS"] = True
DATABASES["default"]["CONN_MAX_AGE"] = env.int("DB_CONN_MAX_AGE", default=60)

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- Authentification ----------------------------------------------------

AUTH_USER_MODEL = "accounts.User"
LOGIN_URL = "storefront:login"
LOGIN_REDIRECT_URL = "storefront:home"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# --- Internationalisation ------------------------------------------------

LANGUAGE_CODE = "fr"
LANGUAGES = [("fr", "Français"), ("en", "English")]
TIME_ZONE = env("TIME_ZONE", default="Africa/Lubumbashi")  # UTC+2

# Ville de la boutique (textes du site, centre des cartes).
SHOP_CITY = env("SHOP_CITY", default="Lubumbashi")
SHOP_MAP_CENTER = (env.float("SHOP_MAP_LAT", default=-11.6647), env.float("SHOP_MAP_LNG", default=27.4794))
USE_I18N = True
USE_TZ = True

# --- Fichiers statiques et médias ----------------------------------------

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"
# Fichiers privés (captures de paiement) : jamais servis publiquement,
# uniquement par une vue qui vérifie les droits.
PRIVATE_MEDIA_ROOT = env.path("PRIVATE_MEDIA_ROOT", default=BASE_DIR / "private_media")

# Production sans S3 : servir les médias par Django (disque persistant Render).
SERVE_MEDIA = env.bool("SERVE_MEDIA", default=False)

# --- Administration, e-mails, adresses publiques -------------------------

# Adresse de l'administration (une adresse moins évidente que /admin/ limite les robots).
ADMIN_URL = env("ADMIN_URL", default="admin/")

# E-mails (réinitialisation du mot de passe). Développement : affichés dans la console.
# Production, ex. : EMAIL_URL=smtp+tls://utilisateur:motdepasse@smtp-relay.brevo.com:587
# Format MAILERS de Django 6.1 (les réglages EMAIL_* sont obsolètes).
# Une variable présente mais vide (secret non rempli) compte comme absente.
_email = environ.Env.email_url_config(env("EMAIL_URL", default="") or "consolemail://")
_smtp_options = {
    "host": _email.get("EMAIL_HOST"),
    "port": _email.get("EMAIL_PORT"),
    "username": _email.get("EMAIL_HOST_USER"),
    "password": _email.get("EMAIL_HOST_PASSWORD"),
    "use_tls": _email.get("EMAIL_USE_TLS"),
    "use_ssl": _email.get("EMAIL_USE_SSL"),
    "timeout": 15,
}
MAILERS = {
    "default": {
        "BACKEND": _email["EMAIL_BACKEND"],
        "OPTIONS": {k: v for k, v in _smtp_options.items() if v not in (None, "")}
        if _email["EMAIL_BACKEND"].endswith("smtp.EmailBackend") else {},
    }
}
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="DSJPO <no-reply@dsjpo.local>")
PASSWORD_RESET_TIMEOUT = 60 * 60 * 24  # lien valable 24 h

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": env("LOG_LEVEL", default="INFO")},
    "loggers": {"django.request": {"handlers": ["console"], "level": "WARNING", "propagate": False}},
}

# --- Django REST Framework -----------------------------------------------

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.ScopedRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "auth": env("THROTTLE_AUTH", default="10/min"),
    },
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=env.int("JWT_ACCESS_MINUTES", default=15)),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=env.int("JWT_REFRESH_DAYS", default=30)),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
}

SPECTACULAR_SETTINGS = {
    "TITLE": "API DSJPO",
    "DESCRIPTION": (
        "API centrale de DSJPO — De rien, je suis partie, j’ai osé.\n\n"
        "Seule source de vérité pour les prix, stocks, commandes, remises et paiements : "
        "l'application mobile et le site web affichent ce que renvoie l'API et ne calculent jamais un montant.\n\n"
        "**Authentification** : `POST /api/v1/auth/token/` puis en-tête `Authorization: Bearer <access>`. "
        "Le jeton d'accès dure 15 minutes ; le renouveler avec `/api/v1/auth/token/refresh/`.\n\n"
        "**Monnaie** : les prix sont en francs congolais (CDF). Ajouter `?currency=USD` pour les voir en dollars ; "
        "la conversion est faite par le serveur avec le taux en vigueur. Un montant est toujours "
        "`{\"amount\": \"56000.00\", \"currency\": \"CDF\"}`.\n\n"
        "**Parcours d'achat** : panier → `POST /api/v1/orders/preview/` (montants exacts) → "
        "`POST /api/v1/orders/` (commande + paiement) → suivi avec `GET /api/v1/orders/{reference}/`.\n\n"
        "**Erreurs** : code 400 avec un objet `{champ: [messages]}` en français ; 401 non connecté ; "
        "403 non autorisé ; 404 introuvable ; 409 conflit ; 429 trop de tentatives."
    ),
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
    "TAGS": [
        {"name": "Authentification"}, {"name": "Catalogue — catégories"}, {"name": "Catalogue — produits"},
        {"name": "Monnaie"}, {"name": "Panier"}, {"name": "Livraison"}, {"name": "Commandes"},
        {"name": "Paiements"}, {"name": "Promotions"}, {"name": "Système"},
    ],
    "ENUM_NAME_OVERRIDES": {
        "OrderStatusEnum": "apps.orders.models.Order.Status",
    },
}

# --- CORS (site web) -----------------------------------------------------

CORS_ALLOWED_ORIGINS = env.list("CORS_ALLOWED_ORIGINS", default=[])

# --- Commandes -----------------------------------------------------------

# Délai pour payer une commande en ligne avant annulation automatique
# (commande `expire_orders`, à planifier toutes les 5 minutes).
ORDER_PAYMENT_TIMEOUT_MINUTES = env.int("ORDER_PAYMENT_TIMEOUT_MINUTES", default=60)

# Seuil d'alerte « stock bas » du tableau de bord (par variante).
LOW_STOCK_THRESHOLD = env.int("LOW_STOCK_THRESHOLD", default=3)

# --- Paiements -----------------------------------------------------------

# Prestataires activés (ordre = ordre d'affichage). Flutterwave / Pesapal : phase 5.
PAYMENT_PROVIDERS = env.list(
    "PAYMENT_PROVIDERS",
    default=[
        "apps.payments.providers.cash.CashOnDeliveryProvider",
        "apps.payments.providers.manual.ManualMobileMoneyProvider",
    ],
)
# Mobile Money « manuel » : délai pour envoyer la capture du paiement.
MANUAL_PAYMENT_TIMEOUT_MINUTES = env.int("MANUAL_PAYMENT_TIMEOUT_MINUTES", default=24 * 60)
PAYMENT_PROOF_MAX_BYTES = 5 * 1024 * 1024
SANDBOX_PAYMENT_SECRET = env("SANDBOX_PAYMENT_SECRET", default="")

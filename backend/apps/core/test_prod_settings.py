"""Les réglages de production refusent de démarrer sans configuration sûre."""

import importlib
import sys

import pytest
from django.core.exceptions import ImproperlyConfigured

BASE = {"DJANGO_SECRET_KEY": "x" * 50, "DATABASE_URL": "postgres://u:p@localhost:5432/db", "DJANGO_ALLOWED_HOSTS": "",
        "EMAIL_URL": "smtp+tls://u:p@smtp.example.com:587"}


def load_prod(monkeypatch, **env):
    for key in ("AWS_STORAGE_BUCKET_NAME", "MEDIA_ROOT", "SERVE_MEDIA", "RENDER_EXTERNAL_HOSTNAME", "PAYMENT_PROVIDERS", "EMAIL_URL"):
        monkeypatch.delenv(key, raising=False)
    for key, value in {**BASE, **env}.items():
        monkeypatch.setenv(key, value)
    for name in ("config.settings.prod", "config.settings.base"):
        sys.modules.pop(name, None)
    try:
        return importlib.import_module("config.settings.prod")
    finally:
        for name in ("config.settings.prod", "config.settings.base"):
            sys.modules.pop(name, None)


def test_refuses_to_start_without_durable_file_storage(monkeypatch):
    with pytest.raises(ImproperlyConfigured, match="Stockage des fichiers"):
        load_prod(monkeypatch, RENDER_EXTERNAL_HOSTNAME="dsjpo.onrender.com")


def test_refuses_to_start_without_host(monkeypatch):
    with pytest.raises(ImproperlyConfigured, match="ALLOWED_HOSTS"):
        load_prod(monkeypatch, AWS_STORAGE_BUCKET_NAME="b", AWS_ACCESS_KEY_ID="k", AWS_SECRET_ACCESS_KEY="s", PRIVATE_STORAGE_BUCKET_NAME="p")


def test_render_with_s3(monkeypatch):
    prod = load_prod(monkeypatch, RENDER_EXTERNAL_HOSTNAME="dsjpo.onrender.com", AWS_STORAGE_BUCKET_NAME="dsjpo-media",
                     AWS_ACCESS_KEY_ID="k", AWS_SECRET_ACCESS_KEY="s", PRIVATE_STORAGE_BUCKET_NAME="dsjpo-private",
                     AWS_S3_ENDPOINT_URL="https://compte.r2.cloudflarestorage.com")
    assert "dsjpo.onrender.com" in prod.ALLOWED_HOSTS
    assert prod.CSRF_TRUSTED_ORIGINS == ["https://dsjpo.onrender.com"]
    assert prod.STORAGES["default"]["BACKEND"] == "storages.backends.s3.S3Storage"
    assert prod.DEBUG is False and prod.SECURE_SSL_REDIRECT is True


def test_render_disk_alternative(monkeypatch, tmp_path):
    prod = load_prod(monkeypatch, DJANGO_ALLOWED_HOSTS="dsjpo.cd", MEDIA_ROOT=str(tmp_path), SERVE_MEDIA="True")
    assert str(prod.MEDIA_ROOT) == str(tmp_path) and prod.SERVE_MEDIA is True


def test_refuses_to_start_without_email(monkeypatch, tmp_path):
    with pytest.raises(ImproperlyConfigured, match="EMAIL_URL"):
        load_prod(monkeypatch, DJANGO_ALLOWED_HOSTS="dsjpo.cd", MEDIA_ROOT=str(tmp_path), SERVE_MEDIA="True", EMAIL_URL="")

import pytest


@pytest.mark.django_db
def test_health(api):
    assert api.get("/api/health/").json() == {"status": "ok"}


@pytest.mark.django_db
def test_openapi_schema_is_valid(api):
    response = api.get("/api/schema/?format=json")
    assert response.status_code == 200
    assert "/api/v1/auth/register/" in response.json()["paths"]


@pytest.mark.django_db
def test_exported_openapi_file_is_up_to_date(tmp_path):
    """docs/openapi.yaml sert aux applications clientes : il doit suivre le code.
    En cas d'échec : python manage.py spectacular --file docs/openapi.yaml"""
    from pathlib import Path

    from django.conf import settings
    from django.core.management import call_command

    fresh = tmp_path / "openapi.yaml"
    call_command("spectacular", file=str(fresh))
    assert fresh.read_text() == (Path(settings.BASE_DIR) / "docs" / "openapi.yaml").read_text()

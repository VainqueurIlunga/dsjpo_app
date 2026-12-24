import pytest

from apps.catalog.models import Category


@pytest.mark.django_db
@pytest.mark.parametrize("path", ["", "add/", "{pk}/change/", "autocomplete/"])
def test_category_admin_pages_render(admin_client, path):
    femme = Category.objects.create(name="Femme")
    Category.objects.create(name="Robes", parent=femme)
    if path == "autocomplete/":
        url = "/admin/autocomplete/?app_label=catalog&model_name=category&field_name=parent&term=Fe"
    else:
        url = "/admin/catalog/category/" + path.format(pk=femme.pk)
    assert admin_client.get(url).status_code == 200

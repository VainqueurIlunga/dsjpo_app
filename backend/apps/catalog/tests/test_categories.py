import pytest
from django.core.exceptions import ValidationError

from apps.catalog.models import Category
from apps.catalog.tree import CategoryTree

pytestmark = pytest.mark.django_db

URL = "/api/v1/catalog/categories/"


@pytest.fixture
def tree():
    """Femme › Robes › Robes de soirée, Femme › Accessoires (masquée), Homme › Robes? non : Homme › Chemises."""
    femme = Category.objects.create(name="Femme", position=1)
    homme = Category.objects.create(name="Homme", position=2)
    robes = Category.objects.create(name="Robes", parent=femme, position=1)
    soiree = Category.objects.create(name="Robes de soirée", parent=robes)
    accessoires = Category.objects.create(name="Accessoires", parent=femme, position=2, is_active=False)
    sacs = Category.objects.create(name="Sacs", parent=accessoires)
    chemises = Category.objects.create(name="Chemises", parent=homme)
    return locals()


class TestPublicRead:
    def test_tree_is_nested_ordered_and_hides_inactive_branches(self, api, tree):
        response = api.get(URL)

        assert response.status_code == 200
        assert [c["slug"] for c in response.data] == ["femme", "homme"]
        femme = response.data[0]
        assert [c["slug"] for c in femme["children"]] == ["robes"]  # Accessoires masquée
        assert femme["children"][0]["children"][0]["slug"] == "robes-de-soiree"

    def test_detail_has_breadcrumb_and_children(self, api, tree):
        response = api.get(f"{URL}robes/")
        assert response.status_code == 200
        assert [c["slug"] for c in response.data["breadcrumb"]] == ["femme"]
        assert [c["slug"] for c in response.data["children"]] == ["robes-de-soiree"]

    def test_inactive_category_and_its_children_are_not_found(self, api, tree):
        assert api.get(f"{URL}accessoires/").status_code == 404
        assert api.get(f"{URL}sacs/").status_code == 404

    def test_staff_sees_inactive_categories(self, staff_api, tree):
        assert staff_api.get(f"{URL}sacs/").status_code == 200

    def test_descendant_ids(self, tree):
        t = CategoryTree()
        femme = t.get("femme")
        assert set(t.descendant_ids(femme)) == {tree["femme"].pk, tree["robes"].pk, tree["soiree"].pk}


class TestSlugs:
    def test_slug_is_generated_and_prefixed_with_parent_on_collision(self, tree):
        robes_homme = Category.objects.create(name="Robes", parent=tree["homme"])
        assert tree["soiree"].slug == "robes-de-soiree"
        assert robes_homme.slug == "homme-robes"

    def test_same_name_twice_under_same_parent_is_refused(self, staff_api, tree):
        response = staff_api.post(URL, {"name": "Robes", "parent": "femme"})
        assert response.status_code == 400

    def test_same_root_name_twice_is_refused(self, staff_api, tree):
        response = staff_api.post(URL, {"name": "Femme"})
        assert response.status_code == 400


class TestWritePermissions:
    def test_anonymous_cannot_create(self, api):
        assert api.post(URL, {"name": "Enfant"}).status_code == 401

    def test_customer_cannot_create(self, auth_api):
        assert auth_api.post(URL, {"name": "Enfant"}).status_code == 403

    def test_staff_creates_subcategory(self, staff_api, tree):
        response = staff_api.post(URL, {"name": "Pantalons", "parent": "homme"})
        assert response.status_code == 201
        assert response.data["slug"] == "pantalons"
        assert Category.objects.get(slug="pantalons").parent == tree["homme"]

    def test_staff_creates_root_category(self, staff_api, tree):
        response = staff_api.post(URL, {"name": "Enfant"})
        assert response.status_code == 201
        assert response.data["parent"] is None


class TestHierarchyRules:
    def test_fourth_level_is_refused(self, staff_api, tree):
        response = staff_api.post(URL, {"name": "Longues", "parent": "robes-de-soiree"})
        assert response.status_code == 400
        assert "parent" in response.data

    def test_moving_a_subtree_too_deep_is_refused(self, staff_api, tree):
        # Robes (2 niveaux) sous Chemises (niveau 2) → 4 niveaux.
        response = staff_api.patch(f"{URL}robes/", {"parent": "chemises"})
        assert response.status_code == 400

    def test_cycle_is_refused(self, staff_api, tree):
        response = staff_api.patch(f"{URL}femme/", {"parent": "robes"})
        assert response.status_code == 400
        tree["femme"].refresh_from_db()
        assert tree["femme"].parent is None

    def test_model_clean_applies_the_same_rules(self, tree):
        femme = tree["femme"]
        femme.parent = tree["soiree"]
        with pytest.raises(ValidationError):
            femme.full_clean()

    def test_moving_a_subtree_within_limits(self, staff_api, tree):
        response = staff_api.patch(f"{URL}robes/", {"parent": "homme"})
        assert response.status_code == 200
        assert api_slugs_under(staff_api, "homme") == ["chemises", "robes"]


class TestDelete:
    def test_category_with_children_cannot_be_deleted(self, staff_api, tree):
        response = staff_api.delete(f"{URL}femme/")
        assert response.status_code == 409
        assert Category.objects.filter(slug="femme").exists()

    def test_empty_category_can_be_deleted(self, staff_api, tree):
        assert staff_api.delete(f"{URL}robes-de-soiree/").status_code == 204


def api_slugs_under(api, slug):
    return [c["slug"] for c in api.get(f"{URL}{slug}/").data["children"]]

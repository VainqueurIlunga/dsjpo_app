from collections import defaultdict

from .models import Category


class CategoryTree:
    """Arbre des catégories construit en une seule requête.

    Pour le public, une catégorie n'est visible que si elle et tous ses
    parents sont actifs. L'équipe (include_inactive=True) voit tout.
    """

    def __init__(self, include_inactive=False):
        categories = list(Category.objects.all())  # déjà triées (position, nom)
        self._children = defaultdict(list)
        for category in categories:
            self._children[category.parent_id].append(category)

        self._visible = {}
        stack = list(self._children[None])
        while stack:
            category = stack.pop()
            if category.is_active or include_inactive:
                self._visible[category.pk] = category
                stack.extend(self._children[category.pk])

    def visible_ids(self):
        return set(self._visible)

    def visible(self):
        return list(self._visible.values())

    def roots(self):
        return self.children_of(None)

    def children_of(self, category):
        key = None if category is None else category.pk
        return [c for c in self._children[key] if c.pk in self._visible]

    def get(self, slug):
        return next((c for c in self._visible.values() if c.slug == slug), None)

    def ancestors(self, category):
        chain, parent_id = [], category.parent_id
        while parent_id is not None:
            parent = self._visible[parent_id]
            chain.append(parent)
            parent_id = parent.parent_id
        return list(reversed(chain))

    def descendant_ids(self, category):
        """Identifiants de la catégorie et de toutes ses sous-catégories visibles
        (servira à lister les produits d'une catégorie et de ses enfants)."""
        ids, stack = [], [category]
        while stack:
            node = stack.pop()
            ids.append(node.pk)
            stack.extend(self.children_of(node))
        return ids

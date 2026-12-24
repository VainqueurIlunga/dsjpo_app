from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, RegexValidator
from django.db import models
from django.utils.text import slugify

from apps.core.models import TimeStampedModel

# Femme › Robes › Robes de soirée : trois niveaux suffisent pour une boutique de mode.
MAX_CATEGORY_DEPTH = 3


class Category(TimeStampedModel):
    name = models.CharField("nom", max_length=100)
    slug = models.SlugField(
        "identifiant d'URL", max_length=120, unique=True, blank=True,
        help_text="Laisser vide pour le générer à partir du nom.",
    )
    parent = models.ForeignKey(
        "self", verbose_name="catégorie parente", related_name="children",
        on_delete=models.PROTECT, null=True, blank=True,
    )
    description = models.TextField("description", blank=True)
    image = models.ImageField("image", upload_to="categories/", blank=True)
    is_active = models.BooleanField(
        "visible", default=True,
        help_text="Une catégorie masquée masque aussi ses sous-catégories.",
    )
    position = models.PositiveSmallIntegerField("ordre d'affichage", default=0)

    class Meta:
        verbose_name = "catégorie"
        verbose_name_plural = "catégories"
        ordering = ["position", "name"]
        constraints = [
            models.UniqueConstraint(
                fields=["parent", "name"], name="unique_category_name_per_parent",
                nulls_distinct=False,
            ),
        ]

    def __str__(self):
        return self.full_path

    # --- Hiérarchie ---------------------------------------------------------

    def ancestors(self):
        """Parents du plus haut au plus proche (sans la catégorie elle-même)."""
        chain, node = [], self.parent
        while node is not None:
            chain.append(node)
            node = node.parent
        return list(reversed(chain))

    @property
    def depth(self):
        return len(self.ancestors()) + 1

    @property
    def full_path(self):
        return " › ".join([a.name for a in self.ancestors()] + [self.name])

    def is_visible(self):
        """Visible par les clients : elle-même et tous ses parents sont actifs."""
        return self.is_active and all(a.is_active for a in self.ancestors())

    def subtree_height(self):
        """Nombre de niveaux de cette catégorie et de ses descendants (1 si aucun enfant)."""
        if not self.pk:
            return 1
        children = list(self.children.all())
        return 1 + max((child.subtree_height() for child in children), default=0)

    @staticmethod
    def validate_parent(category, parent):
        """Refuse les boucles et les arbres plus profonds que MAX_CATEGORY_DEPTH."""
        if parent is None:
            return
        if category is not None and category.pk:
            node = parent
            while node is not None:
                if node.pk == category.pk:
                    raise ValidationError(
                        {"parent": "Une catégorie ne peut pas être rangée dans elle-même ou dans une de ses sous-catégories."}
                    )
                node = node.parent
        height = category.subtree_height() if category is not None else 1
        if parent.depth + height > MAX_CATEGORY_DEPTH:
            raise ValidationError(
                {"parent": f"Au maximum {MAX_CATEGORY_DEPTH} niveaux de catégories."}
            )

    def clean(self):
        super().clean()
        self.validate_parent(self, self.parent)

    # --- Identifiant d'URL --------------------------------------------------

    def _unique_slug(self):
        others = Category.objects.exclude(pk=self.pk)
        candidates = [slugify(self.name)]
        if self.parent is not None:
            candidates.append(slugify(f"{self.parent.slug} {self.name}"))
        for candidate in candidates:
            if candidate and not others.filter(slug=candidate).exists():
                return candidate
        base, n = candidates[-1] or "categorie", 2
        while others.filter(slug=f"{base}-{n}").exists():
            n += 1
        return f"{base}-{n}"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = self._unique_slug()
        super().save(*args, **kwargs)


def unique_value(model, field, base, exclude_pk=None, max_length=None, fallback="item"):
    """Renvoie `base`, ou `base-2`, `base-3`… si la valeur est déjà prise."""
    base = (base or fallback)[: (max_length or 200) - 4]
    others = model.objects.exclude(pk=exclude_pk)
    candidate, n = base, 2
    while others.filter(**{field: candidate}).exists():
        candidate, n = f"{base}-{n}", n + 1
    return candidate


# --- Tailles et couleurs (gérées dynamiquement par l'équipe) ------------------


class Size(models.Model):
    name = models.CharField("taille", max_length=30, unique=True, help_text="Ex. : S, M, L, 38, Taille unique.")
    position = models.PositiveSmallIntegerField("ordre d'affichage", default=0)

    class Meta:
        verbose_name = "taille"
        verbose_name_plural = "tailles"
        ordering = ["position", "name"]

    def __str__(self):
        return self.name


class Color(models.Model):
    name = models.CharField("couleur", max_length=40, unique=True)
    hex_code = models.CharField(
        "code couleur", max_length=7,
        validators=[RegexValidator(r"^#[0-9A-Fa-f]{6}$", "Format attendu : #RRGGBB, par ex. #1240A0.")],
    )
    position = models.PositiveSmallIntegerField("ordre d'affichage", default=0)

    class Meta:
        verbose_name = "couleur"
        verbose_name_plural = "couleurs"
        ordering = ["position", "name"]

    def __str__(self):
        return self.name


# --- Produits -----------------------------------------------------------------


class Product(TimeStampedModel):
    name = models.CharField("nom", max_length=150)
    slug = models.SlugField("identifiant d'URL", max_length=170, unique=True, blank=True)
    category = models.ForeignKey(
        Category, verbose_name="catégorie", related_name="products", on_delete=models.PROTECT
    )
    description = models.TextField("description", blank=True)
    base_price = models.DecimalField(
        "prix (CDF)", max_digits=14, decimal_places=2, validators=[MinValueValidator(Decimal("0"))],
        help_text="Prix de vente en francs congolais. Une variante peut avoir son propre prix.",
    )
    is_active = models.BooleanField("en vente", default=True)
    is_featured = models.BooleanField("mis en avant", default=False)

    class Showcase(models.TextChoices):
        NONE = "", "Aucune"
        RACK = "rack", "Portant (vêtements suspendus)"
        FLOATING = "floating", "En apesanteur (accessoires, chaussures)"

    showcase = models.CharField(
        "présentation 3D", max_length=10, choices=Showcase.choices, default=Showcase.NONE, blank=True,
        help_text="Place le produit dans la vitrine 3D. Il faut au moins une photo « détourée — face ».",
    )

    class Meta:
        verbose_name = "produit"
        verbose_name_plural = "produits"
        ordering = ["-created_at"]

    def __str__(self):
        return self.name

    def is_visible(self):
        return self.is_active and self.category.is_visible()

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_value(Product, "slug", slugify(self.name), self.pk, 170, "produit")
        super().save(*args, **kwargs)


class ProductImage(models.Model):
    class Kind(models.TextChoices):
        PHOTO = "photo", "Photo"
        FRONT = "front", "Détourée — face"
        BACK = "back", "Détourée — dos"

    product = models.ForeignKey(Product, related_name="images", on_delete=models.CASCADE)
    image = models.ImageField("image", upload_to="products/")
    kind = models.CharField(
        "type", max_length=5, choices=Kind.choices, default=Kind.PHOTO,
        help_text="Détourée = PNG sur fond transparent, pour la vitrine 3D. Le dos permet le demi-tour complet.",
    )
    alt_text = models.CharField("texte alternatif", max_length=150, blank=True)
    color = models.ForeignKey(
        Color, verbose_name="couleur montrée", on_delete=models.SET_NULL, null=True, blank=True,
        help_text="Permet d'afficher les bonnes photos quand le client choisit une couleur.",
    )
    position = models.PositiveSmallIntegerField("ordre", default=0)

    class Meta:
        verbose_name = "image"
        verbose_name_plural = "images"
        ordering = ["position", "id"]

    def __str__(self):
        return self.alt_text or f"Image de {self.product}"


class ProductVariant(TimeStampedModel):
    """Combinaison vendable d'un produit (taille × couleur) avec son propre stock."""

    product = models.ForeignKey(Product, verbose_name="produit", related_name="variants", on_delete=models.CASCADE)
    size = models.ForeignKey(Size, verbose_name="taille", on_delete=models.PROTECT, null=True, blank=True)
    color = models.ForeignKey(Color, verbose_name="couleur", on_delete=models.PROTECT, null=True, blank=True)
    sku = models.CharField(
        "référence (SKU)", max_length=64, unique=True, blank=True,
        help_text="Laisser vide pour la générer automatiquement.",
    )
    price = models.DecimalField(
        "prix spécifique (CDF)", max_digits=14, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(Decimal("0"))],
        help_text="Laisser vide pour utiliser le prix du produit.",
    )
    stock = models.PositiveIntegerField(
        "stock", default=0, help_text="Modifié uniquement par les mouvements de stock.",
    )
    is_active = models.BooleanField("en vente", default=True)

    class Meta:
        verbose_name = "variante"
        verbose_name_plural = "variantes"
        ordering = ["product", "size__position", "color__position", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["product", "size", "color"], name="unique_variant_per_product",
                nulls_distinct=False,
            ),
        ]

    def __str__(self):
        return f"{self.product} — {self.label}" if self.label else str(self.product)

    @property
    def label(self):
        return " / ".join(str(x) for x in (self.size, self.color) if x is not None)

    @property
    def unit_price(self):
        return self.price if self.price is not None else self.product.base_price

    def is_sellable(self):
        return self.is_active and self.product.is_visible()

    def save(self, *args, **kwargs):
        if not self.sku:
            base = slugify(" ".join(str(x) for x in (self.product.slug, self.size, self.color) if x)).upper()
            self.sku = unique_value(ProductVariant, "sku", base, self.pk, 64, "SKU")
        super().save(*args, **kwargs)


class Look(TimeStampedModel):
    """Tenue complète portée par un mannequin, présentée dans la vitrine (« Essayez le look »)."""

    name = models.CharField("nom", max_length=100)
    image = models.ImageField(
        "silhouette détourée", upload_to="looks/",
        help_text="Personne en pied, PNG sur fond transparent, de préférence 1200 px de haut.",
    )
    products = models.ManyToManyField(Product, verbose_name="pièces du look", related_name="looks", blank=True)
    is_active = models.BooleanField("visible", default=True)
    position = models.PositiveSmallIntegerField("ordre d'affichage", default=0)

    class Meta:
        verbose_name = "look"
        verbose_name_plural = "looks"
        ordering = ["position", "-created_at"]

    def __str__(self):
        return self.name

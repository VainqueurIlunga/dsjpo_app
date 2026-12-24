from django.core.exceptions import ValidationError as DjangoValidationError
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from .models import Category


class CategorySummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name", "slug"]


class CategoryTreeSerializer(serializers.ModelSerializer):
    """Catégorie avec ses sous-catégories imbriquées (lecture)."""

    parent = serializers.SlugRelatedField(slug_field="slug", read_only=True)
    children = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = ["id", "name", "slug", "parent", "description", "image", "position", "is_active", "children"]

    @extend_schema_field(serializers.ListField(child=serializers.DictField()))
    def get_children(self, category):
        tree = self.context["tree"]
        return CategoryTreeSerializer(tree.children_of(category), many=True, context=self.context).data


class CategoryDetailSerializer(CategoryTreeSerializer):
    """Catégorie + fil d'Ariane (ancêtres), pour la page d'une catégorie."""

    breadcrumb = serializers.SerializerMethodField()

    class Meta(CategoryTreeSerializer.Meta):
        fields = CategoryTreeSerializer.Meta.fields + ["breadcrumb"]

    @extend_schema_field(CategorySummarySerializer(many=True))
    def get_breadcrumb(self, category):
        return CategorySummarySerializer(self.context["tree"].ancestors(category), many=True).data


class CategoryWriteSerializer(serializers.ModelSerializer):
    """Création / modification par l'équipe DSJPO."""

    parent = serializers.SlugRelatedField(
        slug_field="slug", queryset=Category.objects.all(), allow_null=True, required=False
    )

    class Meta:
        model = Category
        fields = ["id", "name", "slug", "parent", "description", "image", "position", "is_active"]
        extra_kwargs = {"slug": {"required": False}}
        # Le validateur automatique de DRF rendrait « parent » obligatoire :
        # l'unicité (parent, nom) est vérifiée dans validate(), y compris à la racine.
        validators = []

    def validate(self, attrs):
        parent = attrs.get("parent", self.instance.parent if self.instance else None)
        name = attrs.get("name", self.instance.name if self.instance else None)
        siblings = Category.objects.filter(parent=parent, name__iexact=name)
        if self.instance is not None:
            siblings = siblings.exclude(pk=self.instance.pk)
        if siblings.exists():
            raise serializers.ValidationError({"name": "Une catégorie porte déjà ce nom à cet endroit."})
        try:
            Category.validate_parent(self.instance, parent)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.message_dict)
        return attrs

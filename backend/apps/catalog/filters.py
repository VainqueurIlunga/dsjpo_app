from rest_framework import serializers

ORDERINGS = {
    "newest": "-created_at",
    "price": "min_price",
    "-price": "-min_price",
    "name": "name",
}


class ProductFilterSerializer(serializers.Serializer):
    """Valide les paramètres de recherche du catalogue."""

    category = serializers.SlugField(required=False, help_text="Slug ; inclut les sous-catégories.")
    q = serializers.CharField(required=False, max_length=100, help_text="Recherche dans le nom et la description.")
    size = serializers.IntegerField(required=False, help_text="Identifiant de taille.")
    color = serializers.IntegerField(required=False, help_text="Identifiant de couleur.")
    min_price = serializers.DecimalField(required=False, max_digits=14, decimal_places=2, help_text="En CDF.")
    max_price = serializers.DecimalField(required=False, max_digits=14, decimal_places=2, help_text="En CDF.")
    in_stock = serializers.BooleanField(required=False, default=None, allow_null=True)
    featured = serializers.BooleanField(required=False, default=None, allow_null=True)
    ordering = serializers.ChoiceField(choices=list(ORDERINGS), required=False, default="newest")

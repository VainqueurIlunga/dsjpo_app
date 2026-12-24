from django.db.models import ProtectedError
from django.http import Http404
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import status, viewsets
from rest_framework.response import Response

from apps.core.permissions import IsStaffOrReadOnly

from .models import Category
from .serializers import CategoryDetailSerializer, CategoryTreeSerializer, CategoryWriteSerializer
from .tree import CategoryTree

TAG = ["Catalogue — catégories"]


@extend_schema_view(
    list=extend_schema(tags=TAG, summary="Arbre des catégories", responses=CategoryTreeSerializer(many=True)),
    retrieve=extend_schema(tags=TAG, summary="Détail d'une catégorie", responses=CategoryDetailSerializer),
    create=extend_schema(tags=TAG, summary="Créer une catégorie (équipe)"),
    update=extend_schema(tags=TAG, summary="Modifier une catégorie (équipe)"),
    partial_update=extend_schema(tags=TAG, summary="Modifier partiellement une catégorie (équipe)"),
    destroy=extend_schema(tags=TAG, summary="Supprimer une catégorie vide (équipe)"),
)
class CategoryViewSet(viewsets.ModelViewSet):
    queryset = Category.objects.all()
    serializer_class = CategoryWriteSerializer
    permission_classes = [IsStaffOrReadOnly]
    lookup_field = "slug"
    pagination_class = None

    def _tree(self):
        return CategoryTree(include_inactive=self.request.user.is_staff)

    def list(self, request, *args, **kwargs):
        tree = self._tree()
        data = CategoryTreeSerializer(tree.roots(), many=True, context={"tree": tree, "request": request}).data
        return Response(data)

    def retrieve(self, request, *args, **kwargs):
        tree = self._tree()
        category = tree.get(kwargs["slug"])
        if category is None:
            raise Http404
        return Response(CategoryDetailSerializer(category, context={"tree": tree, "request": request}).data)

    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return Response(
                {"detail": "Cette catégorie contient des sous-catégories : déplacez-les ou supprimez-les d'abord."},
                status=status.HTTP_409_CONFLICT,
            )

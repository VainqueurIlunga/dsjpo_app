from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import (
    TokenBlacklistView,
    TokenObtainPairView,
    TokenRefreshView,
)

from .services import delete_account, revoke_sessions, send_password_reset
from .serializers import (
    AuthResponseSerializer,
    ChangePasswordSerializer,
    DeleteAccountSerializer,
    PasswordResetRequestSerializer,
    RegisterSerializer,
    TokenPairSerializer,
    UserSerializer,
    tokens_for,
)

TAG = ["Authentification"]


@extend_schema(tags=TAG, summary="Créer un compte client", responses={201: AuthResponseSerializer})
class RegisterView(generics.CreateAPIView):
    """Crée un compte client et renvoie directement les jetons de connexion."""

    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = "auth"

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(
            {"user": UserSerializer(user).data, "tokens": tokens_for(user)},
            status=status.HTTP_201_CREATED,
        )


@extend_schema(tags=TAG, summary="Connexion (e-mail + mot de passe)")
class LoginView(TokenObtainPairView):
    throttle_scope = "auth"


@extend_schema(tags=TAG, summary="Renouveler le jeton d'accès")
class RefreshView(TokenRefreshView):
    pass


@extend_schema(tags=TAG, summary="Déconnexion (invalide le jeton de rafraîchissement)")
class LogoutView(TokenBlacklistView):
    pass


@extend_schema_view(
    get=extend_schema(tags=TAG, summary="Profil de l'utilisateur connecté"),
    put=extend_schema(tags=TAG, summary="Modifier son profil"),
    patch=extend_schema(tags=TAG, summary="Modifier partiellement son profil"),
)
class MeView(generics.RetrieveUpdateAPIView):
    serializer_class = UserSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        return self.request.user


@extend_schema(
    tags=TAG,
    summary="Changer son mot de passe",
    request=ChangePasswordSerializer,
    responses={200: TokenPairSerializer},
)
class ChangePasswordView(APIView):
    """Change le mot de passe, déconnecte tous les autres appareils
    et renvoie de nouveaux jetons pour l'appareil courant."""

    permission_classes = [IsAuthenticated]
    throttle_scope = "auth"

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = request.user
        user.set_password(serializer.validated_data["new_password"])
        user.save(update_fields=["password"])

        revoke_sessions(user)

        return Response(tokens_for(user))


@extend_schema(
    tags=TAG, summary="Mot de passe oublié : recevoir un lien par e-mail",
    request=PasswordResetRequestSerializer, responses={202: None},
)
class PasswordResetRequestView(APIView):
    """Répond toujours de la même façon, que l'adresse soit inscrite ou non."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = "auth"

    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        send_password_reset(request, serializer.validated_data["email"])
        return Response(
            {"detail": "Si un compte existe avec cette adresse, un e-mail de réinitialisation vient d'être envoyé."},
            status=status.HTTP_202_ACCEPTED,
        )


@extend_schema(tags=TAG, summary="Supprimer mon compte", request=DeleteAccountSerializer, responses={204: None})
class DeleteAccountView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "auth"

    def post(self, request):
        serializer = DeleteAccountSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        delete_account(request.user, serializer.validated_data["password"])
        return Response(status=status.HTTP_204_NO_CONTENT)

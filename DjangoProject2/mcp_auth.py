"""Authentification du serveur MCP : le même jeton JWT que l'API REST (workshop Sécurisation)."""
from types import SimpleNamespace

from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.provider import AccessToken as MCPAccessToken
from mcp.server.mcpserver.exceptions import ToolError
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.tokens import AccessToken

from EntreprisesApp.mixins import entreprise_de
from EntreprisesApp.models import Utilisateur


class JWTTokenVerifier:
    """Vérifie le jeton d'accès SimpleJWT envoyé dans l'en-tête Authorization: Bearer."""

    async def verify_token(self, token: str) -> MCPAccessToken | None:
        try:
            jwt = AccessToken(token)  # signature + expiration + type « access »
            user_id = jwt[api_settings.USER_ID_CLAIM]
        except (TokenError, KeyError):
            return None
        # Un compte désactivé après l'émission du jeton est refusé
        if not await Utilisateur.objects.filter(pk=user_id, is_active=True).aexists():
            return None
        return MCPAccessToken(token=token, client_id='transconnect', subject=str(user_id),
                              scopes=[], expires_at=jwt['exp'])


def utilisateur_courant() -> Utilisateur:
    """Équivalent MCP de request.user."""
    access = get_access_token()
    user = access and Utilisateur.objects.select_related('entreprise').filter(
        pk=access.subject, is_active=True).first()
    if not user:
        raise ToolError('Utilisateur non authentifié.')
    return user


def entreprise_courante(type_requis: str | None = None):
    """Équivalent MCP de request.user.entreprise + TransporteurRequisMixin / ChargeurRequisMixin."""
    entreprise = entreprise_de(utilisateur_courant())
    if entreprise is None:
        raise ToolError("Votre compte n'est associé à aucune entreprise.")
    if type_requis and entreprise.type_entreprise != type_requis:
        raise ToolError(f'Action réservée aux entreprises de type {type_requis}.')
    return entreprise


def contexte_serializer() -> dict:
    """context={'request': ...} attendu par les serializers du Jalon 2.

    Ils lisent request.user pour déduire l'entreprise ; dans un outil MCP il n'y a pas de
    requête DRF, on leur fournit donc l'utilisateur du jeton.
    """
    return {'request': SimpleNamespace(user=utilisateur_courant())}

"""Serveur MCP de TransConnect (le config/mcp.py de l'énoncé)."""
from mcp.server.auth.settings import AuthSettings
from mcp.server.mcpserver import MCPServer

from DjangoProject2.mcp_auth import JWTTokenVerifier

mcp = MCPServer(
    'TransConnect',
    instructions='Serveur MCP de la plateforme TransConnect (fret routier en Tunisie).',
    token_verifier=JWTTokenVerifier(),
    auth=AuthSettings(
        issuer_url='http://127.0.0.1:8000',               # qui émet les jetons (api/auth/jwt/)
        resource_server_url='http://127.0.0.1:8000/mcp',  # le serveur MCP lui-même
        # Les jetons sont ceux de l'API REST : ils ne précisent pas leur serveur destinataire.
        # En production, on émettrait des jetons dédiés au serveur MCP (OAuth 2.1).
        validate_token_resource=False,
    ),
)

# Enregistrement des outils de chaque application (même rôle que le router DRF)
import EntreprisesApp.mcp_tools  # noqa: E402,F401
import ExpeditionsApp.mcp_tools  # noqa: E402,F401
import OffresApp.mcp_tools  # noqa: E402,F401
import VehiculesApp.mcp_tools  # noqa: E402,F401

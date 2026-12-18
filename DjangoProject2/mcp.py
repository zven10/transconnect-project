"""Serveur MCP de TransConnect (le config/mcp.py de l'énoncé)."""
from mcp.server.mcpserver import MCPServer

mcp = MCPServer(
    'TransConnect',
    instructions='Serveur MCP de la plateforme TransConnect (fret routier en Tunisie).',
)

# Enregistrement des outils de chaque application (même rôle que le router DRF)
import ExpeditionsApp.mcp_tools  # noqa: E402,F401

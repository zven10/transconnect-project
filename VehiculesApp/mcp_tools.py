"""Outils MCP des véhicules (transporteur)."""
from mcp.types import ToolAnnotations

from DjangoProject2.mcp import mcp
from DjangoProject2.mcp_auth import entreprise_courante

from .serializers import VehiculeSerializer


@mcp.tool(annotations=ToolAnnotations(read_only_hint=True))
def mes_vehicules() -> list[dict]:
    """Liste les véhicules de l'entreprise de l'utilisateur connecté (transporteur)."""
    entreprise = entreprise_courante('transporteur')
    return VehiculeSerializer(entreprise.vehicules.order_by('immatriculation'), many=True).data

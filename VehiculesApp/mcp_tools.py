"""Outils MCP des véhicules (transporteur)."""
from typing import Annotated

from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

from DjangoProject2.mcp import mcp
from DjangoProject2.mcp_auth import entreprise_courante

from .models import Vehicule
from .serializers import VehiculeSerializer


@mcp.tool(annotations=ToolAnnotations(read_only_hint=True))
def mes_vehicules() -> list[dict]:
    """Liste les véhicules de l'entreprise de l'utilisateur connecté (transporteur)."""
    entreprise = entreprise_courante('transporteur')
    return VehiculeSerializer(entreprise.vehicules.order_by('immatriculation'), many=True).data


@mcp.tool(annotations=ToolAnnotations(idempotent_hint=True))
def changer_disponibilite(
    vehicule_id: Annotated[int, Field(description="Identifiant d'un de vos véhicules (voir mes_vehicules)")],
    disponible: Annotated[bool, Field(description='true : proposable dans de nouvelles offres ; false : indisponible')],
) -> dict:
    """Rend un véhicule disponible ou indisponible pour de nouvelles offres."""
    entreprise = entreprise_courante('transporteur')
    try:
        # L'id vient du LLM : on ne cherche que parmi les véhicules de l'entreprise du jeton
        vehicule = Vehicule.objects.get(pk=vehicule_id, entreprise=entreprise)
    except Vehicule.DoesNotExist:
        raise ToolError(f'Véhicule {vehicule_id} introuvable.')
    vehicule.disponible = disponible
    vehicule.save(update_fields=['disponible', 'updated_at'])
    return VehiculeSerializer(vehicule).data

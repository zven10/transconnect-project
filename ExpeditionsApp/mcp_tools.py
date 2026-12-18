"""Outils, ressources et prompts MCP des expéditions."""
from datetime import date
from typing import Annotated

from mcp.types import ToolAnnotations
from pydantic import Field

from DjangoProject2.mcp import mcp

from .models import Expedition
from .serializers import ExpeditionSerializer

# Tout ce que renvoie un outil entre dans le contexte du LLM : réponses limitées
LIMITE = 20


@mcp.tool(annotations=ToolAnnotations(read_only_hint=True))
def rechercher_expeditions(
    ville_depart: Annotated[str | None, Field(description='Ville de départ, ex. Sfax')] = None,
    ville_arrivee: Annotated[str | None, Field(description="Ville d'arrivée, ex. Tunis")] = None,
    date_min: Annotated[date | None, Field(description='Date souhaitée au plus tôt (AAAA-MM-JJ)')] = None,
    date_max: Annotated[date | None, Field(description='Date souhaitée au plus tard (AAAA-MM-JJ)')] = None,
    poids_max_kg: Annotated[float | None, Field(description='Poids maximal transportable, en kg', gt=0)] = None,
) -> list[dict]:
    """Recherche les expéditions publiées sur TransConnect (au plus 20, triées par date souhaitée).

    Tous les filtres sont optionnels et se combinent (ET logique).
    """
    qs = Expedition.objects.filter(statut=Expedition.PUBLIEE).order_by('date_souhaitee')
    if ville_depart:
        qs = qs.filter(ville_depart__iexact=ville_depart)
    if ville_arrivee:
        qs = qs.filter(ville_arrivee__iexact=ville_arrivee)
    if date_min:
        qs = qs.filter(date_souhaitee__gte=date_min)
    if date_max:
        qs = qs.filter(date_souhaitee__lte=date_max)
    if poids_max_kg is not None:
        qs = qs.filter(poids_kg__lte=poids_max_kg)
    return ExpeditionSerializer(qs[:LIMITE], many=True).data

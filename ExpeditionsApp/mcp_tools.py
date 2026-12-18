"""Outils, ressources et prompts MCP des expéditions."""
from datetime import date
from typing import Annotated, Literal

from mcp.server.mcpserver.exceptions import ResourceNotFoundError
from mcp.types import ToolAnnotations
from pydantic import Field

from DjangoProject2.mcp import mcp
from DjangoProject2.mcp_auth import contexte_serializer, entreprise_courante
from DjangoProject2.mcp_utils import enregistrer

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


@mcp.resource('transconnect://expeditions/{reference}', mime_type='application/json')
def fiche_expedition(reference: str) -> dict:
    """Fiche d'une expédition publiée, avec le nombre d'offres déjà reçues."""
    # Rien de plus que rechercher_expeditions : uniquement les expéditions publiées
    expedition = Expedition.objects.filter(reference=reference, statut=Expedition.PUBLIEE).first()
    if expedition is None:
        raise ResourceNotFoundError(f'Aucune expédition publiée {reference}.')
    data = ExpeditionSerializer(expedition).data
    data['nombre_offres'] = expedition.offres.count()
    return data


@mcp.prompt(title='Trajets compatibles avec mon véhicule')
def trajets_compatibles(ville_depart: str, immatriculation: str) -> str:
    """Prépare la demande du transporteur décrite dans l'étude de cas."""
    return (
        f'Je suis transporteur sur TransConnect. Trouve-moi les expéditions au départ de '
        f'{ville_depart} cette semaine, compatibles avec mon véhicule {immatriculation}. '
        f'Utilise mes_vehicules pour connaître sa capacité, puis rechercher_expeditions. '
        f'Présente les résultats dans un tableau (référence, trajet, poids, date) '
        f'et ne propose aucune offre sans ma confirmation.'
    )


# --- Chargeur (mini-projet) ---

@mcp.tool()
def publier_expedition(
    ville_depart: Annotated[str, Field(description='Ville de départ, ex. Sfax')],
    ville_arrivee: Annotated[str, Field(description="Ville d'arrivée, différente du départ, ex. Tunis")],
    poids_kg: Annotated[float, Field(description='Poids total de la marchandise, en kg (strictement positif)')],
    date_souhaitee: Annotated[date, Field(description="Date d'enlèvement souhaitée (AAAA-MM-JJ), non passée")],
    description: Annotated[str, Field(description='Nature de la marchandise, contraintes éventuelles')] = '',
) -> dict:
    """Publie une nouvelle expédition au nom de l'entreprise connectée (chargeur)."""
    entreprise = entreprise_courante('chargeur')
    serializer = ExpeditionSerializer(
        data={
            'ville_depart': ville_depart, 'ville_arrivee': ville_arrivee, 'poids_kg': poids_kg,
            'date_souhaitee': date_souhaitee, 'description': description,
        },
        context=contexte_serializer(),
    )
    return enregistrer(serializer, entreprise=entreprise)


@mcp.tool(annotations=ToolAnnotations(read_only_hint=True))
def mes_expeditions(
    statut: Annotated[
        Literal['publiee', 'attribuee', 'en_cours', 'livree', 'annulee'] | None,
        Field(description='Ne garder que les expéditions dans ce statut'),
    ] = None,
) -> list[dict]:
    """Liste les expéditions de l'entreprise connectée (chargeur), au plus 20, les plus récentes d'abord."""
    qs = entreprise_courante('chargeur').expeditions.order_by('-created_at')
    if statut:
        qs = qs.filter(statut=statut)
    return ExpeditionSerializer(qs[:LIMITE], many=True).data

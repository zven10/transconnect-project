"""Outils MCP des offres."""
from typing import Annotated

from django.core.exceptions import ValidationError
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

from DjangoProject2.mcp import mcp
from DjangoProject2.mcp_auth import contexte_serializer, entreprise_courante
from DjangoProject2.mcp_utils import enregistrer
from ExpeditionsApp.models import Expedition

from .models import Offre
from .serializers import OffreSerializer


@mcp.tool()
def proposer_offre(
    reference: Annotated[str, Field(description="Référence de l'expédition, ex. EXP-26-00001")],
    vehicule_id: Annotated[int, Field(description="Identifiant d'un de vos véhicules (voir mes_vehicules)")],
    prix_tnd: Annotated[float, Field(description='Prix proposé en dinars tunisiens')],
    delai_jours: Annotated[int, Field(description='Délai de livraison en jours')],
) -> dict:
    """Propose une offre sur une expédition publiée, au nom de l'entreprise connectée."""
    entreprise = entreprise_courante('transporteur')
    expedition = Expedition.objects.filter(reference=reference).first()
    if expedition is None:
        raise ToolError(f'Aucune expédition {reference}.')
    serializer = OffreSerializer(
        data={'expedition': expedition.pk, 'vehicule': vehicule_id, 'prix': prix_tnd, 'delai_jours': delai_jours},
        context=contexte_serializer(),
    )
    # transporteur : décidé côté serveur à partir du jeton, jamais par l'IA
    return enregistrer(serializer, transporteur=entreprise)


@mcp.tool(annotations=ToolAnnotations(destructive_hint=True))
def retirer_offre(
    offre_id: Annotated[int, Field(description="Identifiant d'une de vos offres au statut proposee")],
) -> str:
    """Supprime définitivement une offre encore proposée de l'entreprise connectée (transporteur)."""
    entreprise = entreprise_courante('transporteur')
    offre = entreprise.offres.filter(pk=offre_id).first()
    if offre is None:
        raise ToolError(f'Offre {offre_id} introuvable.')
    if offre.statut != Offre.PROPOSEE:
        raise ToolError(f'Seule une offre proposée peut être retirée (statut : {offre.get_statut_display()}).')
    offre.delete()
    return f'Offre {offre_id} retirée.'


# --- Chargeur (mini-projet) ---

@mcp.tool(annotations=ToolAnnotations(read_only_hint=True))
def offres_recues(
    reference: Annotated[str, Field(description="Référence d'une de vos expéditions, ex. EXP-26-00001")],
) -> list[dict]:
    """Liste les offres reçues sur une expédition de l'entreprise connectée (chargeur).

    Triées par prix puis par délai, au plus 20, avec le transporteur et le type de véhicule.
    """
    expedition = entreprise_courante('chargeur').expeditions.filter(reference=reference).first()
    if expedition is None:
        raise ToolError(f'Expédition {reference} introuvable.')
    offres = expedition.offres.select_related('transporteur', 'vehicule').order_by('prix', 'delai_jours')[:20]
    return [
        {
            **OffreSerializer(offre).data,
            'transporteur_nom': offre.transporteur.raison_sociale,
            'type_vehicule': offre.vehicule.get_type_vehicule_display(),
        }
        for offre in offres
    ]


@mcp.tool(annotations=ToolAnnotations(destructive_hint=True))
def accepter_offre(
    offre_id: Annotated[int, Field(description="Identifiant d'une offre reçue (voir offres_recues)")],
) -> dict:
    """Accepte une offre reçue par l'entreprise connectée (chargeur). Action définitive.

    L'expédition est attribuée et les autres offres sont refusées : à n'appeler qu'après
    confirmation explicite de l'utilisateur.
    """
    entreprise = entreprise_courante('chargeur')
    offre = Offre.objects.select_related('expedition', 'vehicule').filter(
        pk=offre_id, expedition__entreprise=entreprise).first()
    if offre is None:
        raise ToolError(f'Offre {offre_id} introuvable.')
    if offre.statut != Offre.PROPOSEE or offre.expedition.statut != Expedition.PUBLIEE:
        raise ToolError('Seule une offre proposée sur une expédition publiée peut être acceptée.')
    offre.statut = Offre.ACCEPTEE
    try:
        offre.save()  # cascade de la règle 5 : dans Offre.save(), pas réécrite ici
    except ValidationError as exc:
        raise ToolError(f"Acceptation refusée - {' '.join(exc.messages)}")
    return OffreSerializer(offre).data


@mcp.prompt(title='Comparer les offres reçues')
def comparer_offres(reference: str) -> str:
    """Prépare la comparaison des offres reçues par un chargeur sur une expédition."""
    return (
        f'Je suis chargeur sur TransConnect. Utilise offres_recues pour lire les offres de mon '
        f'expédition {reference}, puis compare dans un tableau celles au statut proposee : '
        f'transporteur, prix en TND, délai en jours, type de véhicule. Recommande-moi une offre en '
        f"justifiant ton choix. N'accepte aucune offre : la décision me revient."
    )

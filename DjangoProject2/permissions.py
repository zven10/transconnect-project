"""Permissions de l'API TransConnect (workshop Sécurisation).

- has_permission(request, view)          : verrou sur la REQUÊTE (rôle) -> 403 si refus ;
- has_object_permission(request, view, obj) : verrou sur un OBJET précis (propriétaire),
  appelé automatiquement par get_object() (retrieve, update, partial_update, destroy, @action).

Le rôle admin du projet vaut Utilisateur.ROLE_ADMIN ('admin'). IsAdminUser de DRF ne convient
pas : il teste is_staff, pas le champ role.
"""
from rest_framework import permissions

from EntreprisesApp.mixins import entreprise_de
from EntreprisesApp.models import Entreprise, Utilisateur


def est_admin(user):
    return bool(user and user.is_authenticated
                and (user.role == Utilisateur.ROLE_ADMIN or user.is_superuser))


def _a_le_role(user, role):
    """Rôle demandé ET entreprise du même type déjà enregistrée.

    Un compte inscrit reçoit le rôle « chargeur » par défaut avant d'avoir créé son entreprise :
    sans le second test, perform_create() lirait request.user.entreprise inexistante -> 500.
    """
    if not (user and user.is_authenticated and user.role == role):
        return False
    entreprise = entreprise_de(user)
    return entreprise is not None and entreprise.type_entreprise == role


class IsChargeur(permissions.BasePermission):
    """Autorise uniquement les utilisateurs dont le rôle est « chargeur »."""
    message = "Réservé aux chargeurs (compte de rôle chargeur avec son entreprise enregistrée)."

    def has_permission(self, request, view):
        return _a_le_role(request.user, Entreprise.TYPE_CHARGEUR)


class IsTransporteur(permissions.BasePermission):
    """Autorise uniquement les utilisateurs dont le rôle est « transporteur »."""
    message = "Réservé aux transporteurs (compte de rôle transporteur avec son entreprise enregistrée)."

    def has_permission(self, request, view):
        return _a_le_role(request.user, Entreprise.TYPE_TRANSPORTEUR)


class IsOwnerEntrepriseOrAdmin(permissions.BasePermission):
    """Accès à un objet réservé à l'entreprise propriétaire (ou à un admin).

    Le champ propriétaire est lu sur la vue (attribut owner_field, « entreprise » par défaut) :
    Expedition et Vehicule utilisent « entreprise », Offre « transporteur ». Une seule classe
    sert donc les trois ressources, sans duplication.
    """
    message = "Vous n'êtes pas propriétaire de cette ressource."

    def has_object_permission(self, request, view, obj):
        # Le rôle est testé AVANT d'accéder à l'entreprise : un admin n'en a pas forcément.
        if est_admin(request.user):
            return True
        entreprise = entreprise_de(request.user)
        owner_field = getattr(view, 'owner_field', 'entreprise')
        return entreprise is not None and getattr(obj, f'{owner_field}_id') == entreprise.pk

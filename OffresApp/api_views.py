from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, viewsets
from rest_framework.permissions import IsAuthenticated

from DjangoProject2.permissions import IsOwnerEntrepriseOrAdmin, IsTransporteur, est_admin
from EntreprisesApp.mixins import entreprise_de

from .models import Offre
from .serializers import OffreSerializer


class OffreViewSet(viewsets.ModelViewSet):
    serializer_class = OffreSerializer
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ['statut', 'expedition', 'transporteur']
    ordering_fields = ['prix', 'delai_jours', 'created_at']
    # Pour Offre, le champ propriétaire s'appelle transporteur (lu par IsOwnerEntrepriseOrAdmin)
    owner_field = 'transporteur'

    def get_queryset(self):
        """Chacun ne voit que ce que la matrice autorise (une offre hors périmètre -> 404) :
        admin : tout ; transporteur : ses offres ; chargeur : les offres reçues sur ses expéditions."""
        user = self.request.user
        queryset = Offre.objects.select_related('expedition', 'transporteur', 'vehicule').order_by('-created_at')
        if est_admin(user):
            return queryset
        entreprise = entreprise_de(user)
        if entreprise is None:
            return queryset.none()
        if entreprise.est_transporteur:
            return queryset.filter(transporteur=entreprise)
        return queryset.filter(expedition__entreprise=entreprise)

    def get_permissions(self):
        if self.action == 'create':
            return [IsAuthenticated(), IsTransporteur()]
        if self.action in ('update', 'partial_update', 'destroy'):
            return [IsAuthenticated(), IsOwnerEntrepriseOrAdmin()]
        return [IsAuthenticated()]

    def perform_create(self, serializer):
        serializer.save(transporteur=self.request.user.entreprise)

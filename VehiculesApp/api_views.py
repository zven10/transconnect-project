from django.db.models import ProtectedError
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, status, viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from DjangoProject2.permissions import IsOwnerEntrepriseOrAdmin, IsTransporteur

from .models import Vehicule
from .serializers import VehiculeSerializer


class VehiculeViewSet(viewsets.ModelViewSet):
    queryset = Vehicule.objects.select_related('entreprise')
    serializer_class = VehiculeSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['type_vehicule', 'disponible', 'entreprise']
    search_fields = ['immatriculation']
    ordering_fields = ['immatriculation', 'capacite_kg']
    owner_field = 'entreprise'

    def get_permissions(self):
        """Lecture : tout authentifié ; création : transporteur ; modification / suppression :
        transporteur propriétaire ou admin."""
        if self.action == 'create':
            return [IsAuthenticated(), IsTransporteur()]
        if self.action in ('update', 'partial_update', 'destroy'):
            return [IsAuthenticated(), IsOwnerEntrepriseOrAdmin()]
        return [IsAuthenticated()]

    def perform_create(self, serializer):
        serializer.save(entreprise=self.request.user.entreprise)

    def destroy(self, request, *args, **kwargs):
        # Offre.vehicule est en on_delete=PROTECT : sans ce garde-fou, ProtectedError -> 500
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return Response(
                {'detail': "Ce véhicule est référencé par des offres : suppression impossible."},
                status=status.HTTP_409_CONFLICT,
            )

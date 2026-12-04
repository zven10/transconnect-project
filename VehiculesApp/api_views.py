from django.db.models import ProtectedError
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, status, viewsets
from rest_framework.response import Response

from .models import Vehicule
from .serializers import VehiculeSerializer


class VehiculeViewSet(viewsets.ModelViewSet):
    queryset = Vehicule.objects.select_related('entreprise')
    serializer_class = VehiculeSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['type_vehicule', 'disponible', 'entreprise']
    search_fields = ['immatriculation']
    ordering_fields = ['immatriculation', 'capacite_kg']

    def destroy(self, request, *args, **kwargs):
        # Offre.vehicule est en on_delete=PROTECT : sans ce garde-fou, ProtectedError -> 500
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return Response(
                {'detail': "Ce véhicule est référencé par des offres : suppression impossible."},
                status=status.HTTP_409_CONFLICT,
            )

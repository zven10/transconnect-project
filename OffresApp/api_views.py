from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, viewsets

from .models import Offre
from .serializers import OffreSerializer


class OffreViewSet(viewsets.ModelViewSet):
    queryset = Offre.objects.select_related('expedition', 'transporteur', 'vehicule')
    serializer_class = OffreSerializer
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ['statut', 'expedition', 'transporteur']
    ordering_fields = ['prix', 'delai_jours', 'created_at']

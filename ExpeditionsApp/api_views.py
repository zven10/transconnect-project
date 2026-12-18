from django.shortcuts import get_object_or_404
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from DjangoProject2.permissions import IsChargeur, IsOwnerEntrepriseOrAdmin
from OffresApp.serializers import OffreSerializer

from .models import Expedition
from .serializers import ExpeditionSerializer


# ===========================================================================
# Étape A2 — version APIView : chaque verbe HTTP et chaque code de statut écrits à la main
# ===========================================================================

class ExpeditionList(APIView):
    def get(self, request):
        expeditions = Expedition.objects.all()
        serializer = ExpeditionSerializer(expeditions, many=True)
        return Response(serializer.data)

    def post(self, request):
        serializer = ExpeditionSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ExpeditionDetail(APIView):
    def get_object(self, pk):
        return get_object_or_404(Expedition, pk=pk)

    def get(self, request, pk):
        serializer = ExpeditionSerializer(self.get_object(pk))
        return Response(serializer.data)

    def put(self, request, pk):
        # Remplacement complet : tous les champs requis doivent être fournis
        serializer = ExpeditionSerializer(self.get_object(pk), data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def patch(self, request, pk):
        # partial=True : seuls les champs fournis sont validés et modifiés
        serializer = ExpeditionSerializer(self.get_object(pk), data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk):
        self.get_object(pk).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# ===========================================================================
# Étape A3 — version ModelViewSet : les 6 actions (list, create, retrieve, update,
# partial_update, destroy) et leurs codes de statut sont fournis par DRF ; les routes
# sont générées par le DefaultRouter (DjangoProject2/urls.py). Les APIView ci-dessus
# sont conservées pour comparaison mais ne sont plus routées.
# ===========================================================================

class ExpeditionViewSet(viewsets.ModelViewSet):
    queryset = Expedition.objects.select_related('entreprise')
    serializer_class = ExpeditionSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['statut', 'ville_depart', 'ville_arrivee', 'entreprise']
    search_fields = ['reference', 'ville_depart', 'ville_arrivee', 'description']
    ordering_fields = ['date_souhaitee', 'poids_kg', 'created_at']

    def get_permissions(self):
        """Matrice des droits : lecture pour tout authentifié, création par un chargeur,
        modification / suppression par le chargeur propriétaire ou un admin."""
        if self.action == 'create':
            return [IsAuthenticated(), IsChargeur()]
        if self.action in ('update', 'partial_update', 'destroy'):
            return [IsAuthenticated(), IsOwnerEntrepriseOrAdmin()]
        if self.action == 'offres':
            # Révèle les prix de tous les transporteurs : chargeur propriétaire ou admin seulement
            return [IsAuthenticated(), IsOwnerEntrepriseOrAdmin()]
        return [IsAuthenticated()]

    def perform_create(self, serializer):
        # Ne plus faire confiance au client : l'entreprise est celle du compte authentifié
        serializer.save(entreprise=self.request.user.entreprise)

    @action(detail=True, methods=['get'])
    def offres(self, request, pk=None):
        """GET /api/expeditions/{id}/offres/ : les offres reçues par une expédition."""
        expedition = self.get_object()   # -> has_object_permission (propriétaire ou admin)
        offres = expedition.offres.select_related('transporteur', 'vehicule')
        page = self.paginate_queryset(offres)
        if page is not None:
            return self.get_paginated_response(OffreSerializer(page, many=True).data)
        return Response(OffreSerializer(offres, many=True).data)

from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, viewsets

from .models import Entreprise
from .serializers import EntrepriseSerializer


class EntrepriseViewSet(viewsets.ReadOnlyModelViewSet):
    """Lecture seule : une entreprise se crée et se modifie via l'application web
    (formulaire lié au compte connecté), pas par l'API."""

    queryset = Entreprise.objects.all()
    serializer_class = EntrepriseSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['type_entreprise']
    search_fields = ['raison_sociale', 'matricule_fiscal']

from rest_framework import serializers

from .models import Entreprise


class EntrepriseSerializer(serializers.ModelSerializer):
    """Exposée en lecture seule. Le compte propriétaire (utilisateur) n'est jamais publié :
    il donnerait l'identifiant d'un compte à n'importe quel client de l'API."""

    class Meta:
        model = Entreprise
        fields = ['id', 'raison_sociale', 'matricule_fiscal', 'type_entreprise', 'adresse',
                  'created_at', 'updated_at']
        read_only_fields = fields

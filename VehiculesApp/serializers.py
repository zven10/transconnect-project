from rest_framework import serializers

from DjangoProject2.api_mixins import ModelCleanMixin

from .models import Vehicule


class VehiculeSerializer(ModelCleanMixin, serializers.ModelSerializer):
    """immatriculation unique et capacité >= 1 : validateurs de champ ;
    entreprise transporteur et capacité cohérente avec le gabarit : Vehicule.clean()."""

    class Meta:
        model = Vehicule
        fields = '__all__'
        read_only_fields = ['created_at', 'updated_at']

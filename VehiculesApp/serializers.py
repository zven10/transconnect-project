from rest_framework import serializers

from DjangoProject2.api_mixins import ModelCleanMixin
from EntreprisesApp.mixins import entreprise_de

from .models import Vehicule


class VehiculeSerializer(ModelCleanMixin, serializers.ModelSerializer):
    """immatriculation unique et capacité >= 1 : validateurs de champ ;
    entreprise transporteur et capacité cohérente avec le gabarit : Vehicule.clean()."""

    class Meta:
        model = Vehicule
        fields = '__all__'
        # entreprise : déduite de l'utilisateur authentifié (perform_create de la vue)
        read_only_fields = ['entreprise', 'created_at', 'updated_at']

    def preparer_instance(self, instance):
        request = self.context.get('request')
        if instance.entreprise_id is None and request is not None:
            instance.entreprise = entreprise_de(request.user)

from rest_framework import serializers

from DjangoProject2.api_mixins import ModelCleanMixin

from .models import Offre


class OffreSerializer(ModelCleanMixin, serializers.ModelSerializer):
    """Règles 1, 2, 3, 4, 6 et 7 : Offre.clean(), via ModelCleanMixin.

    statut est en lecture seule : accepter une offre déclenche une cascade (expédition
    attribuée, autres offres refusées, véhicule engagé) réservée au flux métier.
    """

    class Meta:
        model = Offre
        fields = '__all__'
        read_only_fields = ['statut', 'date_proposition', 'created_at', 'updated_at']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if isinstance(self.instance, Offre):
            # Une offre ne change pas d'expédition : on ne modifie que prix, délai, véhicule.
            self.fields['expedition'].read_only = True

    def validate(self, attrs):
        if self.instance is not None and self.instance.statut != Offre.PROPOSEE:
            raise serializers.ValidationError(
                {'non_field_errors': ["Seule une offre au statut « proposée » peut être modifiée."]}
            )
        return super().validate(attrs)

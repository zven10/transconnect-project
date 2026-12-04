from rest_framework import serializers

from DjangoProject2.api_mixins import ModelCleanMixin
from EntreprisesApp.mixins import entreprise_de

from .models import Offre


class OffreSerializer(ModelCleanMixin, serializers.ModelSerializer):
    """Règles 1, 2, 3, 4, 6 et 7 : Offre.clean(), via ModelCleanMixin.

    statut est en lecture seule : accepter une offre déclenche une cascade (expédition
    attribuée, autres offres refusées, véhicule engagé) réservée au flux métier.
    transporteur est en lecture seule : il est déduit de l'utilisateur (perform_create).
    """

    class Meta:
        model = Offre
        fields = '__all__'
        read_only_fields = ['transporteur', 'statut', 'date_proposition', 'created_at', 'updated_at']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if isinstance(self.instance, Offre):
            # Une offre ne change pas d'expédition : on ne modifie que prix, délai, véhicule.
            self.fields['expedition'].read_only = True

    def _transporteur(self):
        """Entreprise propriétaire de l'offre : celle de l'offre existante en modification,
        sinon celle de l'utilisateur authentifié (jamais une valeur fournie par le client)."""
        if isinstance(self.instance, Offre):
            return self.instance.transporteur
        return entreprise_de(self.context['request'].user)

    def validate_vehicule(self, value):
        # Le client ne fournit plus transporteur : la règle « le véhicule appartient au
        # transporteur » compare le véhicule à l'entreprise de l'utilisateur authentifié.
        transporteur = self._transporteur()
        if transporteur is None or value.entreprise_id != transporteur.pk:
            raise serializers.ValidationError("Ce véhicule n'appartient pas à votre entreprise.")
        return value

    def preparer_instance(self, instance):
        # clean() (règles 1, 4…) a besoin du transporteur, que perform_create fixera
        if instance.transporteur_id is None:
            instance.transporteur = self._transporteur()

    def validate(self, attrs):
        if self.instance is not None and self.instance.statut != Offre.PROPOSEE:
            raise serializers.ValidationError(
                {'non_field_errors': ["Seule une offre au statut « proposée » peut être modifiée."]}
            )
        return super().validate(attrs)

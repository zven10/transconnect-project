from django.utils import timezone
from rest_framework import serializers

from DjangoProject2.api_mixins import ModelCleanMixin
from EntreprisesApp.mixins import entreprise_de

from .models import Expedition


def _normaliser_ville(ville):
    """« Sfax », « sfax » et « S fax » désignent la même ville : casse et espaces ignorés."""
    return ''.join((ville or '').split()).casefold()


class ExpeditionSerializer(ModelCleanMixin, serializers.ModelSerializer):
    """Validations en 3 couches :
    1. validateurs de champ du modèle (poids > 0), appliqués automatiquement par DRF ;
    2. Model.clean() (entreprise de type chargeur), via ModelCleanMixin ;
    3. règles propres à l'API, ci-dessous (villes différentes, date non passée).
    """

    class Meta:
        model = Expedition
        fields = '__all__'
        # statut : piloté par le cycle de vie (acceptation d'une offre, livraison…), jamais
        # saisi librement par le client de l'API.
        # entreprise : déduite de l'utilisateur authentifié (perform_create), jamais du corps
        # de la requête -> un chargeur ne peut plus publier au nom d'une autre entreprise.
        read_only_fields = ['reference', 'entreprise', 'statut', 'created_at', 'updated_at']

    def preparer_instance(self, instance):
        # À la création, la copie validée par clean() reçoit l'entreprise que perform_create fixera
        request = self.context.get('request')
        if instance.entreprise_id is None and request is not None:
            instance.entreprise = entreprise_de(request.user)

    def validate_date_souhaitee(self, value):
        # En modification, une date déjà enregistrée (devenue passée) reste acceptée telle quelle.
        inchangee = self.instance is not None and value == self.instance.date_souhaitee
        if value < timezone.localdate() and not inchangee:
            raise serializers.ValidationError("La date souhaitée ne peut pas être dans le passé.")
        return value

    def validate(self, attrs):
        # PATCH : un seul des deux champs peut être fourni, l'autre vient de l'instance
        depart = attrs.get('ville_depart', getattr(self.instance, 'ville_depart', None))
        arrivee = attrs.get('ville_arrivee', getattr(self.instance, 'ville_arrivee', None))
        if depart and arrivee and _normaliser_ville(depart) == _normaliser_ville(arrivee):
            raise serializers.ValidationError(
                {'ville_arrivee': "La ville d'arrivée doit être différente de la ville de départ."}
            )
        return super().validate(attrs)

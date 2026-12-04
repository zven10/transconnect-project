"""Outils communs aux serializers de l'API (workshop DRF, étape A2.3)."""
import copy

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers


class ModelCleanMixin:
    """Fait respecter Model.clean() par un ModelSerializer.

    ModelSerializer applique les validateurs de champ du modèle (MinValueValidator, unique…)
    mais n'appelle jamais Model.clean() : sans ce mixin, une règle métier violée n'apparaît
    qu'au save() (qui rappelle full_clean()) sous forme d'une ValidationError Django non
    capturée -> 500. Ici, clean() est exécuté dans validate() sur une COPIE de l'instance
    (l'objet en base n'est jamais modifié si la validation échoue) et ses erreurs deviennent
    une réponse 400 au format DRF.
    """

    def preparer_instance(self, instance):
        """Point d'extension : compléter la copie avant clean() (ex. champ fixé par la vue)."""

    def validate(self, attrs):
        attrs = super().validate(attrs)
        instance = copy.copy(self.instance) if self.instance is not None else self.Meta.model()
        for champ, valeur in attrs.items():
            setattr(instance, champ, valeur)
        self.preparer_instance(instance)
        try:
            instance.clean()
        except DjangoValidationError as exc:
            if hasattr(exc, 'error_dict'):
                raise serializers.ValidationError(exc.message_dict)
            raise serializers.ValidationError({'non_field_errors': exc.messages})
        return attrs

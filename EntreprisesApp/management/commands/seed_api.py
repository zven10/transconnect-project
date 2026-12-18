"""Comptes et jeu d'essai des workshops API REST / Sécurisation (idempotent).

Le mot de passe des comptes de test n'est JAMAIS écrit dans le dépôt :
    python manage.py seed_api --password "<mot de passe>"
ou la variable d'environnement TC_TEST_PASSWORD (fichier .env). Sans l'un ni l'autre,
un mot de passe aléatoire est généré et affiché une seule fois.
"""
import os
import secrets
from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from EntreprisesApp.models import Entreprise, Utilisateur
from ExpeditionsApp.models import Expedition
from OffresApp.models import Offre
from VehiculesApp.models import Vehicule

ENTREPRISES = {
    # username : (raison sociale, matricule fiscal, type, adresse)
    'chargeur_a': ('Carthage Céramique SARL', '2345678ABM000', 'chargeur',
                   'Zone industrielle Poudrière 2, 3000 Sfax'),
    'chargeur_b': ('Medjerda Agro', '3456789BAM000', 'chargeur',
                   'Route de Béja km 12, 9000 Béja'),
    'transporteur_a': ('Sahel Transport', '4567890CBM000', 'transporteur',
                       'Avenue Léopold Senghor, 4000 Sousse'),
    'transporteur_b': ('Cap Bon Logistique', '5678901DAM000', 'transporteur',
                       'Route de Hammamet km 2, 8000 Nabeul'),
}


class Command(BaseCommand):
    help = "Crée chargeur_a/b, transporteur_a/b, admin_a et le jeu d'essai de l'API (idempotent)."

    def add_arguments(self, parser):
        parser.add_argument('--password', help='Mot de passe des comptes de test (sinon TC_TEST_PASSWORD).')

    @transaction.atomic
    def handle(self, *args, **options):
        password = options['password'] or os.environ.get('TC_TEST_PASSWORD')
        genere = not password
        if genere:
            password = secrets.token_urlsafe(12)

        entreprises = {}
        for username, (raison, matricule, type_e, adresse) in ENTREPRISES.items():
            user = self._compte(username, password, role=type_e)
            entreprise, _ = Entreprise.objects.get_or_create(
                matricule_fiscal=matricule,
                defaults=dict(raison_sociale=raison, type_entreprise=type_e, adresse=adresse, utilisateur=user),
            )
            entreprises[username] = entreprise
        self._compte('admin_a', password, role=Utilisateur.ROLE_ADMIN, is_staff=True)

        ta, tb = entreprises['transporteur_a'], entreprises['transporteur_b']
        ca, cb = entreprises['chargeur_a'], entreprises['chargeur_b']
        v1 = self._vehicule('123 TUN 4567', Vehicule.CAMION_PORTEUR, 12_000, ta)
        self._vehicule('45 TUN 1203', Vehicule.FOURGON, 3_200, ta)
        v3 = self._vehicule('210 TUN 8899', Vehicule.SEMI_REMORQUE, 25_000, tb)

        if not Expedition.objects.filter(entreprise__in=[ca, cb]).exists():
            jour = timezone.now().date()
            trajets = [
                (ca, 'Sfax', 'Tunis', '850.00', 'Palettes de carreaux de céramique'),
                (ca, 'Sfax', 'Sousse', '2400.00', 'Sanitaires en céramique'),
                (ca, 'Gabès', 'Sfax', '6000.00', 'Argile et matières premières'),
                (cb, 'Bizerte', 'Tunis', '1200.00', 'Produits laitiers (réfrigéré)'),
                (cb, 'Nabeul', 'Sousse', '3000.00', 'Conserves de tomates'),
                (cb, 'Sousse', 'Bizerte', '9000.00', 'Céréales en sacs'),
            ]
            exps = [
                Expedition.objects.create(entreprise=e, ville_depart=d, ville_arrivee=a, poids_kg=Decimal(p),
                                          date_souhaitee=jour + timedelta(days=7 + i), description=desc)
                for i, (e, d, a, p, desc) in enumerate(trajets)
            ]
            Offre.objects.create(expedition=exps[0], transporteur=ta, vehicule=v1, prix=Decimal('520'), delai_jours=2)
            Offre.objects.create(expedition=exps[0], transporteur=tb, vehicule=v3, prix=Decimal('480'), delai_jours=3)
            Offre.objects.create(expedition=exps[3], transporteur=ta, vehicule=v1, prix=Decimal('390'), delai_jours=1)
            Offre.objects.create(expedition=exps[5], transporteur=tb, vehicule=v3, prix=Decimal('1350'), delai_jours=2)

        self.stdout.write(self.style.SUCCESS(
            'Comptes : chargeur_a, chargeur_b, transporteur_a, transporteur_b, admin_a - '
            + ', '.join(f'{u}: pk {e.pk}' for u, e in entreprises.items())
        ))
        if genere:
            self.stdout.write(self.style.WARNING(
                f'Mot de passe généré (affiché une seule fois, ne pas le versionner) : {password}'
            ))

    @staticmethod
    def _compte(username, password, role, is_staff=False):
        user = Utilisateur.objects.filter(username=username).first()
        if user is None:
            user = Utilisateur(username=username, email=f'{username.replace("_", ".")}.tc@gmail.com',
                               role=role, is_staff=is_staff)
        user.set_password(password)
        user.save()
        return user

    @staticmethod
    def _vehicule(immat, type_v, capacite, entreprise):
        vehicule, _ = Vehicule.objects.get_or_create(
            immatriculation=immat,
            defaults=dict(type_vehicule=type_v, capacite_kg=capacite, entreprise=entreprise),
        )
        return vehicule

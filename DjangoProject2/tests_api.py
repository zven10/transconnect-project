"""Tests de l'API REST (workshops DRF et Sécurisation).

Les comptes sont créés en mémoire pour chaque exécution, avec un mot de passe aléatoire :
aucun mot de passe ni jeton n'est écrit dans le dépôt.
"""
import base64
import secrets
from datetime import timedelta
from decimal import Decimal

import jwt
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from EntreprisesApp.models import Entreprise, Utilisateur
from ExpeditionsApp.models import Expedition
from OffresApp.models import Offre
from VehiculesApp.models import Vehicule

PASSWORD = secrets.token_urlsafe(12)


def creer_jeu_d_essai(cls):
    """Comptes, entreprises, véhicules, expéditions et offres (partagés avec tests_mcp.py)."""
    def compte(username, role, **extra):
        return Utilisateur.objects.create_user(
            username=username, email=f'{username.replace("_", ".")}.test@gmail.com',
            password=PASSWORD, role=role, **extra)

    def entreprise(user, raison, matricule, type_e):
        return Entreprise.objects.create(
            raison_sociale=raison, matricule_fiscal=matricule, type_entreprise=type_e,
            adresse='Adresse de test suffisamment longue, Tunis', utilisateur=user)

    cls.u_ca = compte('chargeur_a', 'chargeur')
    cls.u_cb = compte('chargeur_b', 'chargeur')
    cls.u_ta = compte('transporteur_a', 'transporteur')
    cls.u_tb = compte('transporteur_b', 'transporteur')
    cls.u_admin = compte('admin_a', Utilisateur.ROLE_ADMIN, is_staff=True)
    cls.u_sans = compte('sans_entreprise', 'chargeur')
    cls.ca = entreprise(cls.u_ca, 'Chargeur A', '1111111AAM000', 'chargeur')
    cls.cb = entreprise(cls.u_cb, 'Chargeur B', '2222222BAM000', 'chargeur')
    cls.ta = entreprise(cls.u_ta, 'Transporteur A', '3333333CAM000', 'transporteur')
    cls.tb = entreprise(cls.u_tb, 'Transporteur B', '4444444DAM000', 'transporteur')

    cls.v_ta = Vehicule.objects.create(immatriculation='100 TUN 1000', type_vehicule=Vehicule.CAMION_PORTEUR,
                                       capacite_kg=12_000, entreprise=cls.ta)
    cls.v_ta2 = Vehicule.objects.create(immatriculation='101 TUN 1001', type_vehicule=Vehicule.FOURGON,
                                        capacite_kg=3_000, entreprise=cls.ta)
    cls.v_tb = Vehicule.objects.create(immatriculation='200 TUN 2000', type_vehicule=Vehicule.SEMI_REMORQUE,
                                       capacite_kg=25_000, entreprise=cls.tb)
    cls.demain = timezone.localdate() + timedelta(days=7)
    cls.exp_a = Expedition.objects.create(entreprise=cls.ca, ville_depart='Sfax', ville_arrivee='Tunis',
                                          poids_kg=Decimal('850'), date_souhaitee=cls.demain)
    cls.exp_b = Expedition.objects.create(entreprise=cls.cb, ville_depart='Bizerte', ville_arrivee='Sousse',
                                          poids_kg=Decimal('1200'), date_souhaitee=cls.demain)
    cls.offre_ta = Offre.objects.create(expedition=cls.exp_a, transporteur=cls.ta, vehicule=cls.v_ta,
                                        prix=Decimal('500'), delai_jours=2)
    cls.offre_tb = Offre.objects.create(expedition=cls.exp_a, transporteur=cls.tb, vehicule=cls.v_tb,
                                        prix=Decimal('450'), delai_jours=3)
    cls.offre_tb_expb = Offre.objects.create(expedition=cls.exp_b, transporteur=cls.tb, vehicule=cls.v_tb,
                                             prix=Decimal('700'), delai_jours=1)


class APIBase(APITestCase):
    @classmethod
    def setUpTestData(cls):
        creer_jeu_d_essai(cls)

    def en_tant_que(self, user):
        self.client.force_authenticate(user)

    def expedition_valide(self, **kw):
        return {'ville_depart': 'Sousse', 'ville_arrivee': 'Tunis', 'poids_kg': '100.00',
                'date_souhaitee': str(self.demain), 'description': 'Expédition de test', **kw}


class AuthentificationTests(APIBase):
    def test_anonyme_401_avec_en_tete_www_authenticate(self):
        r = self.client.get('/api/expeditions/')
        self.assertEqual(r.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertIn('WWW-Authenticate', r.headers)

    def test_token_invalide_401(self):
        r = self.client.get('/api/expeditions/', HTTP_AUTHORIZATION='Token abc')
        self.assertEqual(r.status_code, 401)

    def test_token_drf(self):
        r = self.client.post('/api/auth/token/', {'username': 'chargeur_a', 'password': PASSWORD}, format='json')
        self.assertEqual(r.status_code, 200)
        r = self.client.get('/api/expeditions/', HTTP_AUTHORIZATION=f"Token {r.data['token']}")
        self.assertEqual(r.status_code, 200)

    def test_basic(self):
        identifiants = base64.b64encode(f'chargeur_a:{PASSWORD}'.encode()).decode()
        self.client.credentials(HTTP_AUTHORIZATION=f'Basic {identifiants}')
        self.assertEqual(self.client.get('/api/expeditions/').status_code, 200)

    def test_jwt_obtention_appel_et_refresh(self):
        r = self.client.post('/api/auth/jwt/', {'username': 'chargeur_a', 'password': PASSWORD}, format='json')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(set(r.data), {'access', 'refresh'})
        access, refresh = r.data['access'], r.data['refresh']
        self.assertEqual(self.client.get('/api/expeditions/', HTTP_AUTHORIZATION=f'Bearer {access}').status_code, 200)
        r = self.client.post('/api/auth/jwt/refresh/', {'refresh': refresh}, format='json')
        self.assertEqual(r.status_code, 200)
        self.assertIn('access', r.data)

    def test_jwt_falsifie_401(self):
        access = self.client.post('/api/auth/jwt/', {'username': 'chargeur_a', 'password': PASSWORD},
                                  format='json').data['access']
        i = len(access) // 2
        falsifie = access[:i] + ('A' if access[i] != 'A' else 'B') + access[i + 1:]
        r = self.client.get('/api/expeditions/', HTTP_AUTHORIZATION=f'Bearer {falsifie}')
        self.assertEqual(r.status_code, 401)

    def test_jwt_contient_user_id(self):
        access = self.client.post('/api/auth/jwt/', {'username': 'chargeur_a', 'password': PASSWORD},
                                  format='json').data['access']
        payload = jwt.decode(access, options={'verify_signature': False})
        self.assertEqual(payload['user_id'], self.u_ca.user_id)
        self.assertEqual(payload['token_type'], 'access')


class ExpeditionMatriceTests(APIBase):
    """Matrice 401 / 403 de l'étape A5 (cas 3 à 10, les cas 1 et 2 sont dans AuthentificationTests)."""

    def test_3_chargeur_lit(self):
        self.en_tant_que(self.u_ca)
        self.assertEqual(self.client.get('/api/expeditions/').status_code, 200)

    def test_4_transporteur_ne_cree_pas(self):
        self.en_tant_que(self.u_ta)
        self.assertEqual(self.client.post('/api/expeditions/', self.expedition_valide(), format='json').status_code, 403)

    def test_compte_sans_entreprise_ne_cree_pas(self):
        self.en_tant_que(self.u_sans)
        self.assertEqual(self.client.post('/api/expeditions/', self.expedition_valide(), format='json').status_code, 403)

    def test_5_entreprise_deduite_de_l_utilisateur(self):
        self.en_tant_que(self.u_ca)
        r = self.client.post('/api/expeditions/', self.expedition_valide(entreprise=self.cb.pk), format='json')
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.data['entreprise'], self.ca.pk)

    def test_6_patch_expedition_d_un_autre_chargeur_403(self):
        self.en_tant_que(self.u_ca)
        self.assertEqual(self.client.patch(f'/api/expeditions/{self.exp_b.pk}/', {'description': 'x'}).status_code, 403)

    def test_7_patch_de_sa_propre_expedition(self):
        self.en_tant_que(self.u_ca)
        self.assertEqual(self.client.patch(f'/api/expeditions/{self.exp_a.pk}/', {'description': 'ok'}).status_code, 200)

    def test_8_delete_de_sa_propre_expedition(self):
        self.en_tant_que(self.u_ca)
        self.assertEqual(self.client.delete(f'/api/expeditions/{self.exp_a.pk}/').status_code, 204)

    def test_9_admin_supprime_n_importe_quelle_expedition(self):
        self.en_tant_que(self.u_admin)
        self.assertEqual(self.client.delete(f'/api/expeditions/{self.exp_b.pk}/').status_code, 204)

    def test_10_transporteur_ne_supprime_pas(self):
        self.en_tant_que(self.u_ta)
        self.assertEqual(self.client.delete(f'/api/expeditions/{self.exp_b.pk}/').status_code, 403)

    def test_statut_en_lecture_seule(self):
        self.en_tant_que(self.u_ca)
        r = self.client.patch(f'/api/expeditions/{self.exp_a.pk}/', {'statut': 'livree'}, format='json')
        self.assertEqual(r.status_code, 200)
        self.exp_a.refresh_from_db()
        self.assertEqual(self.exp_a.statut, Expedition.PUBLIEE)


class ExpeditionValidationTests(APIBase):
    def setUp(self):
        self.en_tant_que(self.u_ca)

    def poster(self, **kw):
        return self.client.post('/api/expeditions/', self.expedition_valide(**kw), format='json')

    def test_poids_negatif_ou_nul(self):
        for poids in ('-5', '0'):
            r = self.poster(poids_kg=poids)
            self.assertEqual(r.status_code, 400)
            self.assertIn('poids_kg', r.data)

    def test_villes_identiques_casse_et_espaces_ignores(self):
        r = self.poster(ville_depart='Sfax', ville_arrivee=' SFAX ')
        self.assertEqual(r.status_code, 400)
        self.assertIn('ville_arrivee', r.data)

    def test_date_passee(self):
        r = self.poster(date_souhaitee='2020-01-01')
        self.assertEqual(r.status_code, 400)
        self.assertIn('date_souhaitee', r.data)

    def test_patch_partiel_controle_les_villes(self):
        r = self.client.patch(f'/api/expeditions/{self.exp_a.pk}/', {'ville_depart': 'tunis'}, format='json')
        self.assertEqual(r.status_code, 400)

    def test_put_incomplet_400(self):
        r = self.client.put(f'/api/expeditions/{self.exp_a.pk}/', {'description': 'x'}, format='json')
        self.assertEqual(r.status_code, 400)

    def test_inexistante_404(self):
        self.assertEqual(self.client.get('/api/expeditions/999999/').status_code, 404)

    def test_liste_paginee_et_filtres(self):
        r = self.client.get('/api/expeditions/?ville_depart=Sfax')
        self.assertEqual(set(r.data), {'count', 'next', 'previous', 'results'})
        self.assertEqual(r.data['count'], 1)
        self.assertEqual(self.client.get('/api/expeditions/?search=Bizerte').data['count'], 1)


class VehiculeTests(APIBase):
    VEH = {'immatriculation': '300 TUN 3000', 'type_vehicule': 'fourgon', 'capacite_kg': 3000}

    def test_lecture_pour_tout_authentifie(self):
        self.en_tant_que(self.u_ca)
        self.assertEqual(self.client.get('/api/vehicules/').status_code, 200)

    def test_chargeur_ne_cree_pas(self):
        self.en_tant_que(self.u_ca)
        self.assertEqual(self.client.post('/api/vehicules/', self.VEH, format='json').status_code, 403)

    def test_entreprise_deduite_de_l_utilisateur(self):
        self.en_tant_que(self.u_ta)
        r = self.client.post('/api/vehicules/', {**self.VEH, 'entreprise': self.tb.pk}, format='json')
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.data['entreprise'], self.ta.pk)

    def test_capacite_incoherente_400(self):
        self.en_tant_que(self.u_ta)
        r = self.client.post('/api/vehicules/', {**self.VEH, 'capacite_kg': 9000}, format='json')
        self.assertEqual(r.status_code, 400)
        self.assertIn('capacite_kg', r.data)

    def test_autre_transporteur_403_proprietaire_200(self):
        self.en_tant_que(self.u_tb)
        self.assertEqual(self.client.patch(f'/api/vehicules/{self.v_ta2.pk}/', {'capacite_kg': 2000}).status_code, 403)
        self.en_tant_que(self.u_ta)
        self.assertEqual(self.client.patch(f'/api/vehicules/{self.v_ta2.pk}/', {'capacite_kg': 2000}).status_code, 200)

    def test_admin_supprime(self):
        self.en_tant_que(self.u_admin)
        self.assertEqual(self.client.delete(f'/api/vehicules/{self.v_ta2.pk}/').status_code, 204)

    def test_vehicule_reference_par_une_offre_409(self):
        self.en_tant_que(self.u_ta)
        self.assertEqual(self.client.delete(f'/api/vehicules/{self.v_ta.pk}/').status_code, 409)


class OffreTests(APIBase):
    def offre(self, **kw):
        return {'expedition': self.exp_b.pk, 'vehicule': self.v_ta.pk, 'prix': '300', 'delai_jours': 2, **kw}

    def ids_visibles(self, user):
        self.en_tant_que(user)
        return {o['id'] for o in self.client.get('/api/offres/').data['results']}

    def test_queryset_filtre_par_role(self):
        tout = {self.offre_ta.pk, self.offre_tb.pk, self.offre_tb_expb.pk}
        self.assertEqual(self.ids_visibles(self.u_admin), tout)
        self.assertEqual(self.ids_visibles(self.u_ta), {self.offre_ta.pk})
        self.assertEqual(self.ids_visibles(self.u_tb), {self.offre_tb.pk, self.offre_tb_expb.pk})
        self.assertEqual(self.ids_visibles(self.u_ca), {self.offre_ta.pk, self.offre_tb.pk})
        self.assertEqual(self.ids_visibles(self.u_cb), {self.offre_tb_expb.pk})
        self.assertEqual(self.ids_visibles(self.u_sans), set())

    def test_offre_hors_perimetre_404(self):
        self.en_tant_que(self.u_ta)
        self.assertEqual(self.client.get(f'/api/offres/{self.offre_tb.pk}/').status_code, 404)

    def test_chargeur_ne_cree_pas(self):
        self.en_tant_que(self.u_ca)
        self.assertEqual(self.client.post('/api/offres/', self.offre(), format='json').status_code, 403)

    def test_transporteur_deduit_de_l_utilisateur(self):
        self.en_tant_que(self.u_ta)
        r = self.client.post('/api/offres/', self.offre(transporteur=self.tb.pk), format='json')
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.data['transporteur'], self.ta.pk)

    def test_vehicule_d_un_autre_transporteur_400(self):
        self.en_tant_que(self.u_ta)
        r = self.client.post('/api/offres/', self.offre(vehicule=self.v_tb.pk), format='json')
        self.assertEqual(r.status_code, 400)
        self.assertIn('vehicule', r.data)

    def test_regles_metier_du_modele(self):
        self.en_tant_que(self.u_ta)
        # Règle 4 : doublon d'offre proposée
        r = self.client.post('/api/offres/', self.offre(expedition=self.exp_a.pk), format='json')
        self.assertEqual(r.status_code, 400)
        # Règle 7 : fourgon 3 000 kg pour une expédition de 1 200 kg -> OK ; on alourdit l'expédition
        Expedition.objects.filter(pk=self.exp_b.pk).update(poids_kg=Decimal('5000'))
        r = self.client.post('/api/offres/', self.offre(vehicule=self.v_ta2.pk), format='json')
        self.assertEqual(r.status_code, 400)

    def test_modification_par_le_proprietaire_seulement(self):
        self.en_tant_que(self.u_ca)   # voit l'offre (reçue) mais n'en est pas propriétaire
        self.assertEqual(self.client.patch(f'/api/offres/{self.offre_ta.pk}/', {'prix': '1'}).status_code, 403)
        self.en_tant_que(self.u_ta)
        r = self.client.patch(f'/api/offres/{self.offre_ta.pk}/', {'prix': '480', 'statut': 'acceptee'}, format='json')
        self.assertEqual(r.status_code, 200)
        self.offre_ta.refresh_from_db()
        self.assertEqual(self.offre_ta.prix, Decimal('480'))
        self.assertEqual(self.offre_ta.statut, Offre.PROPOSEE)   # statut en lecture seule

    def test_admin_supprime(self):
        self.en_tant_que(self.u_admin)
        self.assertEqual(self.client.delete(f'/api/offres/{self.offre_ta.pk}/').status_code, 204)

    def test_action_offres_reservee_au_chargeur_proprietaire(self):
        url = f'/api/expeditions/{self.exp_a.pk}/offres/'
        for user, attendu in ((self.u_ta, 403), (self.u_cb, 403), (self.u_ca, 200), (self.u_admin, 200)):
            self.en_tant_que(user)
            self.assertEqual(self.client.get(url).status_code, attendu, user.username)
        self.assertEqual(self.client.get(url).data['count'], 2)


class EntrepriseTests(APIBase):
    def test_lecture_seule_sans_compte_proprietaire(self):
        self.en_tant_que(self.u_ta)
        r = self.client.get('/api/entreprises/')
        self.assertEqual(r.status_code, 200)
        self.assertNotIn('utilisateur', r.data['results'][0])
        self.assertEqual(self.client.post('/api/entreprises/', {}).status_code, 405)
        self.assertEqual(self.client.delete(f'/api/entreprises/{self.ta.pk}/').status_code, 405)

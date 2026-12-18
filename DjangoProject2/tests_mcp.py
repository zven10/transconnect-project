"""Tests du serveur MCP (Jalon 3), sans réseau ni LLM.

Client(mcp) se connecte au serveur en mémoire ; l'identité est posée comme le fait le middleware
d'authentification, à partir d'un vrai jeton vérifié par JWTTokenVerifier.
TransactionTestCase : le SDK exécute les outils synchrones dans un autre thread, qui ne verrait
pas les données d'une transaction de test non validée.
"""
import asyncio
import json

import httpx2
from django.test import TransactionTestCase, override_settings
from mcp import Client, MCPError
from mcp.server.auth.middleware.auth_context import auth_context_var
from mcp.server.auth.middleware.bearer_auth import AuthenticatedUser
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from DjangoProject2.asgi import application
from DjangoProject2.mcp import mcp
from DjangoProject2.mcp_auth import JWTTokenVerifier
from DjangoProject2.tests_api import creer_jeu_d_essai
from ExpeditionsApp.models import Expedition
from OffresApp.models import Offre


# Les mots de passe ne sont jamais vérifiés ici : hachage rapide pour créer les comptes
@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class MCPBase(TransactionTestCase):
    def setUp(self):
        creer_jeu_d_essai(self)

    def session(self, user, scenario):
        """Exécute scenario(client) avec le jeton de user."""
        async def executer():
            acces = await JWTTokenVerifier().verify_token(str(AccessToken.for_user(user)))
            jeton = auth_context_var.set(AuthenticatedUser(acces))
            try:
                async with Client(mcp) as client:
                    return await scenario(client)
            finally:
                auth_context_var.reset(jeton)
        return asyncio.run(executer())

    def outil(self, user, nom, **arguments):
        r = self.session(user, lambda c: c.call_tool(nom, arguments))
        if r.is_error:
            return r.content[0].text
        if r.structured_content:
            return r.structured_content['result']
        return json.loads(r.content[0].text)

    def ressource(self, user, uri):
        return json.loads(self.session(user, lambda c: c.read_resource(uri)).contents[0].text)


class AuthentificationMCPTests(MCPBase):
    def post(self, **headers):
        async def executer():
            transport = httpx2.ASGITransport(app=application)
            async with httpx2.AsyncClient(transport=transport, base_url='http://127.0.0.1:8000') as client:
                return await client.post('/mcp', headers=headers)
        return asyncio.run(executer())

    def verifier(self, jeton):
        return asyncio.run(JWTTokenVerifier().verify_token(str(jeton)))

    def test_sans_jeton_401(self):
        r = self.post()
        self.assertEqual(r.status_code, 401)
        self.assertIn('oauth-protected-resource', r.headers['WWW-Authenticate'])

    def test_jeton_refresh_401(self):
        r = self.post(Authorization=f'Bearer {RefreshToken.for_user(self.u_ta)}')
        self.assertEqual(r.status_code, 401)

    def test_verification_du_jeton(self):
        jeton = AccessToken.for_user(self.u_ta)
        self.assertEqual(self.verifier(jeton).subject, self.u_ta.pk)
        self.assertIsNone(self.verifier('abc'))
        self.u_ta.is_active = False
        self.u_ta.save()
        self.assertIsNone(self.verifier(jeton))

    def test_aucun_outil_ne_prend_l_entreprise_en_parametre(self):
        outils = self.session(self.u_ta, lambda c: c.list_tools()).tools
        self.assertEqual({o.name for o in outils}, {
            'rechercher_expeditions', 'publier_expedition', 'mes_expeditions', 'mes_vehicules',
            'changer_disponibilite', 'proposer_offre', 'retirer_offre', 'offres_recues', 'accepter_offre'})
        for outil in outils:
            parametres = outil.input_schema.get('properties', {})
            self.assertFalse({p for p in parametres if 'entreprise' in p or 'transporteur' in p}, outil.name)


class TransporteurMCPTests(MCPBase):
    def offre(self, **kw):
        return {'reference': self.exp_b.reference, 'vehicule_id': self.v_ta.pk, 'prix_tnd': 300, 'delai_jours': 2, **kw}

    def test_recherche_uniquement_publiees(self):
        Expedition.objects.filter(pk=self.exp_b.pk).update(statut=Expedition.EN_COURS)
        r = self.outil(self.u_ta, 'rechercher_expeditions')
        self.assertEqual([e['reference'] for e in r], [self.exp_a.reference])
        self.assertEqual(len(self.outil(self.u_ta, 'rechercher_expeditions', ville_depart='sfax')), 1)
        self.assertEqual(self.outil(self.u_ta, 'rechercher_expeditions', date_max='2020-01-01'), [])
        self.assertIn('greater than 0', self.outil(self.u_ta, 'rechercher_expeditions', poids_max_kg=-5))

    def test_mes_vehicules(self):
        ids = {v['id'] for v in self.outil(self.u_ta, 'mes_vehicules')}
        self.assertEqual(ids, {self.v_ta.pk, self.v_ta2.pk})
        self.assertIn('type transporteur', self.outil(self.u_ca, 'mes_vehicules'))
        self.assertIn('aucune entreprise', self.outil(self.u_sans, 'mes_vehicules'))

    def test_proposer_offre(self):
        r = self.outil(self.u_ta, 'proposer_offre', **self.offre())
        self.assertEqual((r['transporteur'], r['statut']), (self.ta.pk, 'proposee'))
        self.assertIn('déjà une offre', self.outil(self.u_ta, 'proposer_offre', **self.offre()))

    def test_proposer_offre_refusee(self):
        self.assertIn('vehicule', self.outil(self.u_ta, 'proposer_offre', **self.offre(vehicule_id=self.v_tb.pk)))
        self.assertIn('prix', self.outil(self.u_ta, 'proposer_offre', **self.offre(prix_tnd=0)))
        self.assertIn('Aucune expédition', self.outil(self.u_ta, 'proposer_offre', **self.offre(reference='EXP-26-99999')))

    def test_changer_disponibilite_d_un_concurrent(self):
        arguments = {'vehicule_id': self.v_ta.pk, 'disponible': False}
        self.assertIn('introuvable', self.outil(self.u_tb, 'changer_disponibilite', **arguments))
        self.v_ta.refresh_from_db()
        self.assertTrue(self.v_ta.disponible)
        self.assertFalse(self.outil(self.u_ta, 'changer_disponibilite', **arguments)['disponible'])

    def test_retirer_offre(self):
        self.assertIn('introuvable', self.outil(self.u_tb, 'retirer_offre', offre_id=self.offre_ta.pk))
        self.assertTrue(Offre.objects.filter(pk=self.offre_ta.pk).exists())
        self.outil(self.u_ta, 'retirer_offre', offre_id=self.offre_ta.pk)
        self.assertFalse(Offre.objects.filter(pk=self.offre_ta.pk).exists())

    def test_retirer_offre_acceptee_refuse(self):
        self.offre_ta.statut = Offre.ACCEPTEE
        self.offre_ta.save()
        self.assertIn('Seule une offre proposée', self.outil(self.u_ta, 'retirer_offre', offre_id=self.offre_ta.pk))


class ChargeurMCPTests(MCPBase):
    def expedition(self, **kw):
        return {'ville_depart': 'Sfax', 'ville_arrivee': 'Gabès', 'poids_kg': 400, 'date_souhaitee': str(self.demain), **kw}

    def test_publier_expedition(self):
        r = self.outil(self.u_ca, 'publier_expedition', **self.expedition())
        self.assertEqual((r['entreprise'], r['statut']), (self.ca.pk, 'publiee'))
        self.assertIn('type chargeur', self.outil(self.u_ta, 'publier_expedition', **self.expedition()))

    def test_publier_expedition_erreurs_lisibles(self):
        for champ, valeur in (('poids_kg', -5), ('ville_arrivee', ' SFAX '), ('date_souhaitee', '2020-01-01')):
            r = self.outil(self.u_ca, 'publier_expedition', **self.expedition(**{champ: valeur}))
            self.assertIn(f'Données refusées - {champ}', r)

    def test_mes_expeditions_appartenance(self):
        self.assertEqual([e['reference'] for e in self.outil(self.u_cb, 'mes_expeditions')], [self.exp_b.reference])
        self.assertEqual(self.outil(self.u_cb, 'mes_expeditions', statut='livree'), [])

    def test_offres_recues_triees_et_appartenance(self):
        r = self.outil(self.u_ca, 'offres_recues', reference=self.exp_a.reference)
        self.assertEqual([o['id'] for o in r], [self.offre_tb.pk, self.offre_ta.pk])  # 450 puis 500
        self.assertIn('introuvable', self.outil(self.u_cb, 'offres_recues', reference=self.exp_a.reference))

    def test_accepter_offre_cascade_et_appartenance(self):
        self.assertIn('introuvable', self.outil(self.u_cb, 'accepter_offre', offre_id=self.offre_ta.pk))
        self.offre_ta.refresh_from_db()
        self.assertEqual(self.offre_ta.statut, Offre.PROPOSEE)
        self.assertEqual(self.outil(self.u_ca, 'accepter_offre', offre_id=self.offre_ta.pk)['statut'], 'acceptee')
        self.exp_a.refresh_from_db()
        self.offre_tb.refresh_from_db()
        self.assertEqual((self.exp_a.statut, self.offre_tb.statut), (Expedition.ATTRIBUEE, Offre.REFUSEE))
        self.assertIn('Seule une offre', self.outil(self.u_ca, 'accepter_offre', offre_id=self.offre_tb.pk))


class RessourcesEtPromptsTests(MCPBase):
    def test_fiche_expedition(self):
        uri = f'transconnect://expeditions/{self.exp_a.reference}'
        self.assertEqual(self.ressource(self.u_ta, uri)['nombre_offres'], 2)

        async def lire_inconnue(client):
            with self.assertRaisesMessage(MCPError, 'Aucune expédition publiée'):
                await client.read_resource('transconnect://expeditions/EXP-26-99999')
        self.session(self.u_ta, lire_inconnue)

    def test_mon_entreprise(self):
        r = self.ressource(self.u_ca, 'transconnect://entreprises/moi')
        self.assertEqual(r['raison_sociale'], 'Chargeur A')
        self.assertNotIn('utilisateur', r)

    def test_prompts(self):
        for nom, arguments, attendu in (
            ('trajets_compatibles', {'ville_depart': 'Sfax', 'immatriculation': '1 TUN 1'}, '1 TUN 1'),
            ('comparer_offres', {'reference': 'EXP-26-00001'}, 'EXP-26-00001'),
        ):
            r = self.session(self.u_ca, lambda c: c.get_prompt(nom, arguments))
            self.assertIn(attendu, r.messages[0].content.text)

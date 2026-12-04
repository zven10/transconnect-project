# TransConnect — Workshop Python Framework for the Web (2026-2027)

Plateforme de mise en relation chargeurs / transporteurs (Django 5.2).

| App | Modèles | Pages publiques |
|---|---|---|
| `EntreprisesApp` | `Utilisateur` (AbstractUser), `Entreprise` | `/entreprises/` |
| `VehiculesApp` | `Vehicule` | `/vehicules/` |
| `ExpeditionsApp` | `Expedition` | `/expeditions/` |
| `OffresApp` | `Offre` | `/offres/` |

## Lancer le projet

```powershell
uv sync
Copy-Item .env.example .env   # puis renseigner DJANGO_SECRET_KEY (clé générée, jamais versionnée)
uv run python manage.py migrate
uv run python manage.py seed_demo --password "<mot de passe de démo>"
uv run python manage.py seed_api --password "<mot de passe de test>"
uv run python manage.py createsuperuser
uv run python manage.py runserver
```

- Site public : http://127.0.0.1:8000/
- Admin : http://127.0.0.1:8000/admin/ — tableau de bord d'intégrité : http://127.0.0.1:8000/admin/health-check/
- API REST : http://127.0.0.1:8000/api/ (Browsable API, connexion via http://127.0.0.1:8000/api-auth/login/)
- Tests : `uv run python manage.py test` (102 tests : règles métier, vues, action admin, health-check, authentification web, API REST et sa sécurité)
- Comptes : http://127.0.0.1:8000/comptes/login/ · http://127.0.0.1:8000/comptes/inscription/

Base de données : `ghassen.sqlite3` (nom de l'étudiant). Comptes de démonstration du site (`seed_demo`) : `sotupa.demo` (chargeur), `transsahel.demo` et `capbon.demo` (transporteurs). Comptes de test de l'API (`seed_api`) : `chargeur_a`, `chargeur_b`, `transporteur_a`, `transporteur_b`, `admin_a`. Les mots de passe ne sont jamais écrits dans le dépôt : ils sont passés en `--password`, ou lus dans `TC_TEST_PASSWORD` (`.env`), sinon générés aléatoirement et affichés une seule fois.

## Partie Models

- **Utilisateur** : PK `user_id` au format `AAuserNN` (ex. `26user00`, compteur 00–99 par année), email `@gmail.com` uniquement, rôle `chargeur / transporteur / admin` auto-assigné (superuser → admin ; compte rattaché à une entreprise → type de l'entreprise). `AUTH_USER_MODEL = 'EntreprisesApp.Utilisateur'`.
- **Entreprise** : `matricule_fiscal` validé par la regex du matricule tunisien, `adresse` ≥ 20 caractères, OneToOne vers `Utilisateur`.
- **Vehicule** : capacité > 0, entreprise transporteur obligatoire, capacité cohérente avec le gabarit.
- **Expedition** : référence `EXP-AA-NNNNN` séquentielle, poids > 0, entreprise chargeur obligatoire, statut par défaut `publiee`.
- **Offre** : prix > 0, délai ≥ 1, `date_proposition` en `auto_now_add`.

Règles métier (`clean()` + `save()` qui rappelle `full_clean()`), toutes testées :

1. Seul un transporteur propose une offre.
2. Le véhicule appartient au transporteur de l'offre.
3. Nouvelles offres uniquement sur une expédition `publiee`.
4. Pas deux offres `proposee` d'une même entreprise sur la même expédition.
5. Acceptation → expédition `attribuee`, autres offres `proposee` → `refusee`, véhicule retenu indisponible (le véhicule redevient disponible quand l'expédition est `livree`/`annulee`).
6. Véhicule indisponible interdit sur une nouvelle offre.
7. Gabarit / capacité compatibles avec le poids (camionnette 1,5 t · fourgon 3,5 t · porteur 19 t · semi 26 t).

## Partie Admin

ModelAdmin pour les 5 modèles (list_display, list_filter, search_fields, list_editable, ordering, date_hierarchy, list_per_page, fieldsets, readonly_fields, autocomplete_fields), badges de statut colorés (Expedition et Offre), `VehiculeInline` (Tabular, éditable) dans Entreprise, `OffreInline` (Stacked, lecture seule, `show_change_link`) dans Expedition, filtre « En retard », lecture seule dynamique d'une offre acceptée, actions « Clôturer les expéditions sélectionnées » et « Exporter en CSV », branding TransConnect (`TransConnectAdminSite`, `templates/admin/base_site.html`).

### Tableau de bord d'intégrité (`/admin/health-check/`)

Vue enregistrée par surcharge de `get_urls()` sur `TransConnectAdminSite` (`DjangoProject2/admin_site.py`), requêtes ORM uniquement (`filter`, `annotate`, `Count`, `Exists`).

| Contrôle | Règle protégée | Scénario réaliste d'apparition |
|---|---|---|
| Offres orphelines | 3, 5 | Expédition annulée/livrée via `Expedition.objects.filter(...).update(statut=...)` : les offres actives ne sont pas refusées. |
| Expéditions bloquées (> 7 j en `publiee`) | suivi opérationnel | Aucune offre acceptée, ou acceptation faite par `.update()` sans changer l'expédition. |
| Transporteurs sans flotte | 2, 6 | Import en masse d'entreprises (`bulk_create`) sans leurs véhicules, ou suppression de la flotte. |
| Incohérence de disponibilité | 5, 6 | Offre acceptée par `.update()` : le véhicule reste `disponible=True` et peut être proposé ailleurs. |
| Doublons de proposition | 4 | `bulk_create` d'offres ou `.update(statut='proposee')` pour « réactiver » des offres retirées. |
| Offre acceptée sur expédition non attribuée | 5 | Exactement la manipulation de l'atelier Admin §VII : `Offre.objects.filter(pk=…).update(statut='acceptee')`. |

Résultat sur les données du seed : aucune anomalie (toutes les écritures passent par `save()`). Après la manipulation du §VII (`.update()` sur une offre de `EXP-26-00001`), les contrôles « Offre acceptée sur expédition non attribuée » et « Incohérence de disponibilité » remontent `EXP-26-00001` — vérifié par `OffresApp.tests.HealthCheckTests`.

## Parties Views 1 & 2

- `urls.py` par application avec `app_name` et routes nommées, inclus depuis `DjangoProject2/urls.py`.
- FBV de la partie 1 (liste / détail / suppression protégée) conservées dans chaque `views.py` comme référence ; les routes actives pointent vers les CBV équivalentes, avec les **mêmes noms** (`liste`, `detail`, `supprimer`).
- CRUD complet en CBV (`ListView`, `DetailView`, `CreateView`, `UpdateView`, `DeleteView`) pour Entreprise, Véhicule, Expédition et Offre, avec un `ModelForm` par entité listant explicitement ses champs.
- `base.html` avec barre de navigation et messages ; templates utilisant `{% empty %}` et les filtres `date`, `default`, `floatformat`, `truncatewords`, `pluralize`, `yesno`, `upper`, `title`, `timesince`, `linebreaksbr`, `default_if_none`, `truncatechars`, `length`.
- Actions qui modifient des données uniquement en POST avec `{% csrf_token %}` (suppression, acceptation, retrait d'offre) ; pattern Post/Redirect/Get.
- Parcours complet : fiche expédition → « Proposer une offre » (choix du transporteur) → formulaire filtré → retour sur l'expédition → « Accepter » (POST → cascade règle 5).

### Comparaison FBV / CBV

| | FBV (`liste_vehicules`, `detail_vehicule`, `supprimer_vehicule`) | CBV (`VehiculeListView`, `VehiculeDetailView`, `VehiculeDeleteView`) |
|---|---|---|
| Lignes | ~17 lignes pour les 3 vues | ~25 lignes, mais pagination, gestion GET/POST et 404 inclus |
| Lisibilité | tout est visible dans la fonction | le comportement par défaut est hérité, il faut connaître la classe parente |
| Personnalisation | naturelle pour une logique non-CRUD (`accepter_offre`, `proposer_offre` restent en FBV) | points d'extension ciblés : `get_queryset`, `get_context_data`, `get_form`, `form_valid`, `get_success_url` |
| Création / modification | demanderait de réécrire le cycle `is_valid` + PRG à la main | `CreateView` / `UpdateView` + `success_url` gèrent le PRG nativement |

La chasse au mass assignment est documentée dans `AI_LOG.md` (entrée 4).

## Partie Authentification

| Élément | Où |
|---|---|
| `LOGIN_URL = 'login'`, `LOGIN_REDIRECT_URL` / `LOGOUT_REDIRECT_URL = 'expeditions:liste'` | `DjangoProject2/settings.py` |
| `comptes/` → `django.contrib.auth.urls` (login, logout, password_change…) ; `comptes/inscription/` | `DjangoProject2/urls.py` |
| Templates `registration/login.html` (champ caché `next`), `inscription.html`, `password_change_form.html`, `password_change_done.html` | `EntreprisesApp/templates/registration/` (`EntreprisesApp` placée avant l'admin dans `INSTALLED_APPS`) |
| Déconnexion par formulaire POST + `{% csrf_token %}` ; barre de navigation selon `user.is_authenticated` et le type d'entreprise (« Mes véhicules » / « Publier une expédition ») | `templates/base.html` |
| `InscriptionForm(UserCreationForm)` : `username`, `email`, `telephone` (jamais `role`, `is_staff`, `is_superuser`) ; `InscriptionView` + `login()` → création de l'entreprise | `EntreprisesApp/forms.py`, `EntreprisesApp/views.py` |
| `TransporteurRequisMixin`, `ChargeurRequisMixin` (`LoginRequiredMixin` + `UserPassesTestMixin`) | `EntreprisesApp/mixins.py` |
| `mon_entreprise` disponible dans tous les templates | `EntreprisesApp/context_processors.py` |

Parcours : inscription → création de l'entreprise (rattachée à `request.user`) → ajout d'un véhicule → dépôt d'une offre → déconnexion (testé de bout en bout : `EntreprisesApp.tests.ParcoursCompletTests`).

Contrôle d'accès par vue :

| Vue | Anonyme | Connecté, mauvais type | Connecté, objet d'une autre entreprise |
|---|---|---|---|
| `ExpeditionCreateView` (`expeditions/ajouter/`, sans paramètre) | → connexion | 403 | — (entreprise fixée depuis `request.user`) |
| `ExpeditionUpdateView` / `DeleteView`, FBV `supprimer_expedition` | → connexion | 403 | 404 |
| `OffreCreateView` (`offres/ajouter/`, sans `entreprise_id`) | → connexion | 403 | — (transporteur fixé depuis `request.user`) |
| `OffreUpdateView` / `DeleteView`, `retirer_offre` | → connexion | 403 | 404 |
| `accepter_offre` (POST) | → connexion | — | 404 (seul le chargeur de l'expédition) |
| `VehiculeCreateView` (sans champ `entreprise`) | → connexion | 403 | — |
| `VehiculeUpdateView` / `DeleteView` (`VehiculesDeMonEntrepriseMixin`) | → connexion | 403 | 404 |
| `EntrepriseCreateView` / `UpdateView` / `DeleteView` | → connexion | — | 404 |

Les pages de lecture (listes et détails) restent publiques ; les boutons Modifier / Supprimer / Accepter / Proposer ne s'affichent qu'au propriétaire ou au bon type d'entreprise, mais c'est la vue qui protège (un bouton masqué n'empêche pas de taper l'URL).

### Rapport — authentification vs autorisation

**L'authentification** répond à « qui es-tu ? » : Django vérifie le mot de passe (`LoginView`), puis `login()` enregistre l'identifiant dans la session, et chaque requête suivante retrouve `request.user`. `LoginRequiredMixin` / `@login_required` ne vérifient que cela : il y a un utilisateur connecté.

**L'autorisation** répond à « as-tu le droit de faire *ceci* sur *cet objet* ? ». Lors de la manipulation de la section VII, le transporteur A, correctement connecté, a pu ouvrir `/vehicules/2/modifier/` et modifier puis supprimer le véhicule du transporteur B : `UpdateView` chargeait l'objet avec `Vehicule.objects.all()` puis `pk=2`, sans regarder à qui il appartenait. Être connecté ne donnait donc aucune garantie sur les données touchées.

La correction se fait à deux niveaux : par **rôle** (`UserPassesTestMixin.test_func()` → 403 si l'entreprise n'est pas du bon type) et par **appartenance** (`get_queryset()` filtré sur `request.user.entreprise` → 404, pour ne même pas confirmer que l'objet existe). Comme pour le mass assignment, tout ce qui touche à l'appartenance est décidé côté serveur à partir de `request.user`, jamais à partir d'une valeur envoyée par le client (champ de formulaire, paramètre `entreprise_id` ou `pk` dans l'URL).

## Workshop DRF — Partie A

Branche `jalon-2`. Chaque application a son `serializers.py` et son `api_views.py` ; les règles communes de validation sont dans `DjangoProject2/api_mixins.py`.

### A1.1 — Inventaire : où vit chaque règle dans le modèle `Expedition` ?

| Règle | `validators=[...]` | `clean()` | `save()` | `constraints` | Absente |
|---|:-:|:-:|:-:|:-:|:-:|
| Poids strictement positif | ✔ (`MinValueValidator(0.01)`) | | (via `full_clean()`) | | |
| Entreprise de type chargeur | | ✔ | (via `full_clean()`) | | |
| Villes de départ et d'arrivée différentes | | | | | ✔ |
| Date souhaitée non passée | | | | | ✔ |

Preuve dans le shell (`full_clean()` sur une expédition avec une entreprise transporteur, un poids de -5, Sfax → Sfax et une date de 2020) : `{'poids_kg': ['Le poids doit être strictement positif.'], 'entreprise': ['Une expédition doit être publiée par une entreprise de type chargeur.']}`. Les villes identiques et la date passée ne sont pas signalées : le modèle ne les connaît pas.

### A2 — CRUD avec `APIView` (`ExpeditionList`, `ExpeditionDetail`)

| # | Requête | Attendu | Observé |
|---|---|---|---|
| 1 | `GET /api/expeditions/` | 200 + liste JSON | 200 |
| 2 | `POST` jeu de données valide | 201 + objet créé (référence générée) | 201 (`EXP-26-00010`) |
| 3 | `POST` poids négatif | 400 + message | 400 `{"poids_kg": ["Assurez-vous que cette valeur est supérieure ou égale à 0.01."]}` |
| 4 | `GET /api/expeditions/{id}/` | 200 | 200 |
| 5 | `GET /api/expeditions/9999/` | 404 | 404 |
| 6 | `PUT` avec toutes les données | 200 | 200 |
| 7 | `PUT` avec un payload incomplet | 400 | 400 (`ville_depart`, `ville_arrivee`, `poids_kg`, `date_souhaitee`, `entreprise` : « Ce champ est obligatoire. ») |
| 8 | `PATCH {"description": "..."}` | 200 | 200 (seule la description change) |
| 9 | `DELETE /api/expeditions/{id}/` | 204 sans corps | 204 |
| 10 | `DELETE` du même id | 404 | 404 |

Rejoué après le passage au `ModelViewSet` + `DefaultRouter` : mêmes codes.

> Note Windows : envoyer des accents (« céramique ») avec `curl -d '...'` depuis Git Bash donne `400 JSON parse error - 'utf-8' codec can't decode byte 0xe9` (la console n'envoie pas de l'UTF-8). Écrire le JSON dans un fichier UTF-8 et utiliser `curl --data-binary @fichier.json`, ou passer par la Browsable API / Postman.

### A2.1 — Le serializer applique-t-il les règles ? (avant les validations)

| # | `POST` | Observé | Explication |
|---|---|---|---|
| 1 | Jeu de données valide | 201 | |
| 2 | `poids_kg = -5` | 400 | `MinValueValidator` du champ, repris automatiquement par `ModelSerializer` (avec le message de DRF) |
| 3 | `poids_kg = 0` | 400 | idem |
| 4 | entreprise de type transporteur | **500** | la règle est dans `clean()`, que DRF n'appelle pas ; `save()` rappelle `full_clean()` → `ValidationError` Django non gérée |
| 5 | `ville_arrivee = ville_depart` | **201** | règle absente : donnée invalide enregistrée |
| 6 | date passée (2020-01-01) | **201** | règle absente : donnée invalide enregistrée |

### A2.4 — Après les validations du serializer

`ModelCleanMixin.validate()` exécute `Model.clean()` sur une **copie** de l'instance (en PATCH, les champs absents gardent leur valeur ; l'objet réel n'est pas touché si la validation échoue) et convertit les erreurs en 400. `ExpeditionSerializer` ajoute les règles propres à l'API.

| # | `POST` | Observé |
|---|---|---|
| 1 | Jeu de données valide | 201 |
| 2–3 | `poids_kg = -5` / `0` | 400 `{"poids_kg": [...]}` |
| 4 | entreprise transporteur | 400 `{"entreprise": ["Une expédition doit être publiée par une entreprise de type chargeur."]}` |
| 5 | `" SFAX "` → `"Sfax"` (casse et espaces ignorés) | 400 `{"ville_arrivee": ["La ville d'arrivée doit être différente de la ville de départ."]}` |
| 6 | date passée | 400 `{"date_souhaitee": ["La date souhaitée ne peut pas être dans le passé."]}` |
| — | `PATCH {"ville_depart": "tunis"}` sur Sfax → Tunis | 400 (l'autre ville vient de l'instance) |
| — | `"statut": "livree"` dans le POST | ignoré (champ en lecture seule), statut `publiee` |

### Questions

1. **APIView vs ModelViewSet.** Avec `APIView` : 2 classes et 7 méthodes (`get`/`post` ; `get_object`, `get`, `put`, `patch`, `delete`), avec chaque code de statut écrit à la main. Avec `ModelViewSet` : 1 classe, 2 attributs (`queryset`, `serializer_class`), aucune méthode, et le `DefaultRouter` génère les routes. On gagne le code répétitif (validation → 400, 201, 204, 404 via `get_object_or_404`), des routes cohérentes, la page racine `/api/`, et des points d'extension uniformes (`get_queryset`, `get_permissions`, `perform_create`, `@action`) réutilisés ensuite pour la sécurité, la pagination et les filtres.
2. **Quand garder une APIView / `@api_view` ?** Pour un endpoint qui n'est pas un CRUD sur un modèle : un calcul (devis selon poids et distance), une statistique agrégée, un webhook, une opération sur plusieurs ressources, ou un endpoint d'authentification (comme `obtain_auth_token`). Pour une action liée à une ressource, un `@action` sur le ViewSet suffit (ex. `/api/expeditions/{id}/offres/`).
3. **PUT incomplet → 400, PATCH → 200.** `PUT` est un remplacement complet : le serializer est construit sans `partial`, donc chaque champ requis absent est une erreur. `PATCH` construit le serializer avec `partial=True` : seuls les champs fournis sont validés et modifiés, les autres gardent leur valeur.
4. **Où vit chaque règle ?** Poids > 0 : dans le modèle (`validators`), car c'est un invariant de la donnée, appliqué partout (admin, formulaires, ORM via `save()`) ; DRF le reprend automatiquement. Entreprise chargeur : dans le modèle (`clean()`), car c'est une règle métier vraie quel que soit le canal ; l'API l'applique via `ModelCleanMixin`. Villes différentes et date non passée : dans le serializer, ce sont des règles de **saisie** (une date devient « passée » avec le temps : la mettre dans `clean()` rendrait invalides, et non enregistrables par `save()`, toutes les expéditions anciennes). L'admin applique `clean()` car il passe par un `ModelForm`, dont `is_valid()` appelle `full_clean()` ; un `ModelSerializer` n'est pas un formulaire Django et ne valide que les champs et ses propres méthodes `validate_*` / `validate()`.
5. **500 vs 400.** Une `ValidationError` levée par le serializer pendant `is_valid()` est attendue par DRF, qui la transforme en réponse 400 avec le détail des erreurs. Une exception levée dans `save()` arrive après la validation, pendant l'enregistrement : c'est une `django.core.exceptions.ValidationError` (pas celle de DRF) que la vue ne gère pas, donc une erreur serveur 500, sans message exploitable pour le client.
6. **`entreprise` fournie par le client.** N'importe quel client peut publier une expédition au nom de n'importe quelle entreprise chargeur (usurpation), et les données ne prouvent plus qui a publié quoi. L'entreprise doit être déduite de l'utilisateur authentifié et le champ passer en lecture seule : c'est ce que fait le workshop Sécurité (étape A4).

## API REST

Toutes les routes exigent un utilisateur authentifié (voir « Sécurité »). Listes paginées (`?page=`, 10 par page).

| Endpoint | Méthodes | Filtres / recherche / tri |
|---|---|---|
| `/api/` | GET | page racine du `DefaultRouter` |
| `/api/expeditions/` · `/api/expeditions/{id}/` | GET, POST · GET, PUT, PATCH, DELETE | `?statut=`, `?ville_depart=`, `?ville_arrivee=`, `?entreprise=`, `?search=` (référence, villes, description), `?ordering=date_souhaitee\|poids_kg\|created_at` |
| `/api/expeditions/{id}/offres/` | GET | offres reçues par l'expédition (`@action`) |
| `/api/vehicules/` · `/api/vehicules/{id}/` | GET, POST · GET, PUT, PATCH, DELETE (409 si le véhicule est référencé par une offre) | `?type_vehicule=`, `?disponible=`, `?entreprise=`, `?search=` (immatriculation), `?ordering=immatriculation\|capacite_kg` |
| `/api/offres/` · `/api/offres/{id}/` | GET, POST · GET, PUT, PATCH, DELETE | `?statut=`, `?expedition=`, `?transporteur=`, `?ordering=prix\|delai_jours\|created_at` |
| `/api/entreprises/` · `/api/entreprises/{id}/` | GET (lecture seule) | `?type_entreprise=`, `?search=` (raison sociale, matricule) |
| `/api/auth/token/` | POST | `{"username", "password"}` → `{"token"}` |
| `/api/auth/jwt/` · `/api/auth/jwt/refresh/` | POST | → `{"access", "refresh"}` · `{"refresh"}` → `{"access"}` |
| `/api-auth/login/` | GET, POST | connexion par session pour la Browsable API |

`Utilisateur` n'est pas exposé, et `EntrepriseSerializer` ne publie pas le champ `utilisateur`. Champs en lecture seule : `reference`, `statut` et `entreprise` (Expedition) ; `entreprise` (Vehicule) ; `transporteur`, `statut` et, en modification, `expedition` (Offre).

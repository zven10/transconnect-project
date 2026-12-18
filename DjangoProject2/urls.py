from django.contrib import admin
from django.urls import include, path
from rest_framework.authtoken.views import obtain_auth_token
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from EntreprisesApp.api_views import EntrepriseViewSet
from EntreprisesApp.views import InscriptionView
from ExpeditionsApp.api_views import ExpeditionViewSet
from OffresApp.api_views import OffreViewSet
from VehiculesApp.api_views import VehiculeViewSet

from .views import AccueilView

# API REST : le routeur génère /api/<ressource>/ et /api/<ressource>/<pk>/ pour chaque ViewSet
# (+ /api/expeditions/<pk>/offres/ pour l'@action) et une racine navigable /api/.
router = DefaultRouter()
router.register('expeditions', ExpeditionViewSet, basename='expedition')
router.register('vehicules', VehiculeViewSet, basename='vehicule')
router.register('offres', OffreViewSet, basename='offre')
router.register('entreprises', EntrepriseViewSet, basename='entreprise')

urlpatterns = [
    path('', AccueilView.as_view(), name='accueil'),
    path('admin/', admin.site.urls),
    # Authentification : inscription (vue maison) + vues fournies par Django
    # (login, logout, password_change, password_change_done, password_reset…), sans app_name.
    path('comptes/inscription/', InscriptionView.as_view(), name='inscription'),
    path('comptes/', include('django.contrib.auth.urls')),
    path('entreprises/', include('EntreprisesApp.urls')),
    path('vehicules/', include('VehiculesApp.urls')),
    path('expeditions/', include('ExpeditionsApp.urls')),
    path('offres/', include('OffresApp.urls')),

    # API REST. Étape A2 (APIView, routes écrites à la main), remplacée par le routeur :
    # path('api/expeditions/', ExpeditionList.as_view()),
    # path('api/expeditions/<int:pk>/', ExpeditionDetail.as_view()),
    path('api/', include(router.urls)),
    # Authentification de l'API
    path('api-auth/', include('rest_framework.urls')),   # login/logout de la Browsable API (session)
    path('api/auth/token/', obtain_auth_token),           # POST username/password -> {"token": ...}
    path('api/auth/jwt/', TokenObtainPairView.as_view()),  # -> {"refresh": ..., "access": ...}
    path('api/auth/jwt/refresh/', TokenRefreshView.as_view()),  # refresh -> nouvel access
]

"""Point d'entrée ASGI : le site Django, l'API REST et le serveur MCP dans le même processus.

    uv run uvicorn DjangoProject2.asgi:application --reload

runserver sert toujours le site et l'API, mais pas /mcp.
"""
import os

from django.conf import settings
from django.contrib.staticfiles.handlers import ASGIStaticFilesHandler
from django.core.asgi import get_asgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'DjangoProject2.settings')

django_app = get_asgi_application()
if settings.DEBUG:  # comme runserver : servir les fichiers statiques en développement
    django_app = ASGIStaticFilesHandler(django_app)

# Après get_asgi_application() : les outils importent des modèles, Django doit être prêt
from DjangoProject2.mcp import mcp  # noqa: E402

mcp_app = mcp.streamable_http_app()
MCP_PREFIXES = ('/mcp', '/.well-known/oauth-protected-resource')


async def application(scope, receive, send):
    """Aiguillage : /mcp vers le serveur MCP, tout le reste vers Django."""
    # lifespan (démarrage / arrêt d'uvicorn) : ignoré par Django, nécessaire au serveur MCP
    if scope['type'] == 'lifespan' or scope.get('path', '').startswith(MCP_PREFIXES):
        await mcp_app(scope, receive, send)
    else:
        await django_app(scope, receive, send)

from mcp.server.mcpserver.exceptions import ToolError


def enregistrer(serializer, **champs_serveur) -> dict:
    """Valide puis enregistre un serializer DRF ; une erreur de validation devient une ToolError.

    champs_serveur : champs en lecture seule fixés par le serveur (équivalent de perform_create).
    """
    if not serializer.is_valid():
        details = '; '.join(
            f"{champ} : {' '.join(str(m) for m in messages)}"
            for champ, messages in serializer.errors.items()
        )
        raise ToolError(f'Données refusées - {details}')
    serializer.save(**champs_serveur)
    return serializer.data

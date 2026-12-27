from django.conf import settings


def beacon_globals(request):
    """
    Expose safe public configuration to templates.
    NOTE: GOOGLE_ROUTES_SERVER_API_KEY is NEVER exposed here.
    """
    return {
        "GOOGLE_MAPS_BROWSER_API_KEY": settings.GOOGLE_MAPS_BROWSER_API_KEY,
        "MAP_MODE_GOOGLE": bool(settings.GOOGLE_MAPS_BROWSER_API_KEY),
        "DB_ENGINE_LABEL": (
            "PostgreSQL" if settings.DB_ENGINE in ("postgresql", "postgres") else "SQLite (sementara)"
        ),
        "APP_IS_PROTOTYPE": True,
    }

from django.conf import settings

from apps.core.services.auth_service import get_user_role_label


def beacon_globals(request):
    """Expose safe public configuration to templates."""
    user = getattr(request, "user", None)
    is_admin = bool(
        user
        and user.is_authenticated
        and (user.is_staff or user.is_superuser)
    )
    return {
        "DB_ENGINE_LABEL": "PostgreSQL",
        "APP_IS_PROTOTYPE": True,
        "USER_ROLE_LABEL": get_user_role_label(user) if user and user.is_authenticated else "",
        "USER_IS_ADMIN": is_admin,
    }

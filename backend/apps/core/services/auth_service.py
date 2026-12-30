"""
Role and permission helpers built on Django's built-in Group & Permission models.
- Operator: operational access to requests, ambulances, routes, missions, locations, logs.
- Administrator: staff/superuser access (Django Admin + User Management).
"""
from django.contrib.auth.models import Group, Permission, User
from django.contrib.contenttypes.models import ContentType

from apps.core.models import ActivityLog, Ambulance, EmergencyRequest, Location, Mission, RoadSegment

OPERATOR_GROUP_NAME = "Operator"
ADMINISTRATOR_GROUP_NAME = "Administrator"


def ensure_operator_group() -> Group:
    """
    Create or return the `Operator` group with operational permissions only
    (no user-management or admin-panel privileges).
    """
    group, _ = Group.objects.get_or_create(name=OPERATOR_GROUP_NAME)
    operational_models = (
        Location,
        RoadSegment,
        Ambulance,
        EmergencyRequest,
        Mission,
        ActivityLog,
    )
    content_types = ContentType.objects.get_for_models(*operational_models).values()
    allowed_perms = Permission.objects.filter(
        content_type__in=content_types,
        codename__regex=r"^(view|add|change)_",
    )
    group.permissions.set(allowed_perms)
    return group


def ensure_administrator_group() -> Group:
    """Create or return the `Administrator` group."""
    group, _ = Group.objects.get_or_create(name=ADMINISTRATOR_GROUP_NAME)
    return group


def register_operator_user(
    *,
    full_name: str,
    username: str,
    email: str,
    password: str,
) -> User:
    """
    Create a new User with Django's password hashing and assign the limited
    Operator role (never staff, never superuser).
    """
    parts = full_name.strip().split(None, 1)
    first_name = parts[0] if parts else ""
    last_name = parts[1] if len(parts) > 1 else ""

    user = User.objects.create_user(
        username=username.strip(),
        email=email.strip().lower(),
        password=password,
        first_name=first_name,
        last_name=last_name,
    )
    # Explicitly enforce non-privileged account flags
    user.is_staff = False
    user.is_superuser = False
    user.is_active = True
    user.save(update_fields=["is_staff", "is_superuser", "is_active"])

    operator_group = ensure_operator_group()
    user.groups.add(operator_group)

    ActivityLog.objects.create(
        category=ActivityLog.Category.SYSTEM,
        title=f"Registrasi akun Operator baru: {user.username}",
        detail=f"Nama: {full_name.strip()} • Peran: Operator",
        actor=user,
        is_simulation=False,
    )
    return user


def get_user_role_label(user: User) -> str:
    """Return human-readable role name for UI display."""
    if user.is_superuser or user.is_staff or user.groups.filter(name=ADMINISTRATOR_GROUP_NAME).exists():
        return "Administrator"
    return "Operator"

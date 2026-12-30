"""
Custom authentication backend allowing users to log in using either their
username or their email address (case-insensitive for email), while still
using Django's built-in password hashing and user_can_authenticate checks.
"""
from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend


class UsernameOrEmailBackend(ModelBackend):
    """Authenticate against `username` or case-insensitive `email`."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        UserModel = get_user_model()
        identifier = username if username is not None else kwargs.get(UserModel.USERNAME_FIELD)
        if not identifier or password is None:
            return None

        identifier = str(identifier).strip()
        user = None

        if "@" in identifier:
            # Email login (case-insensitive)
            matches = list(UserModel._default_manager.filter(email__iexact=identifier)[:2])
            if len(matches) == 1:
                user = matches[0]
            else:
                # Avoid ambiguity if legacy duplicate emails ever existed
                for candidate in matches:
                    if candidate.check_password(password) and self.user_can_authenticate(candidate):
                        return candidate
                return None
        else:
            user = UserModel._default_manager.filter(username=identifier).first()

        if user is None:
            # Run the default password hasher once to reduce timing side-channel
            UserModel().set_password(password)
            return None

        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None

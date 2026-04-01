from django.contrib.auth import authenticate
from django.core.exceptions import ValidationError

from .models import User


class UserService:
    @staticmethod
    def register(email: str, password: str, username: str = "") -> User:
        """Register a new user, enforcing basic validation."""
        if not email:
            raise ValidationError("Email is required.")
        if User.objects.filter(email=email).exists():
            raise ValidationError("A user with this email already exists.")

        user = User.objects.create_user(email=email, password=password, username=username)
        return user  # type: ignore[no-any-return]

    @staticmethod
    def authenticate(email: str, password: str) -> User | None:
        """Wrapper around Django authenticate."""
        user = authenticate(email=email, password=password)
        if isinstance(user, User):
            return user
        return None

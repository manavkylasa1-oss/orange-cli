# cli_orange/orange_services/auth.py
import hashlib

from cli_orange.domain.errors import AuthError
from db import get_session
from cli_orange.data.models import UserDB


def _hash(pw: str) -> str:
    return hashlib.sha256(pw.encode()).hexdigest()


class AuthService:
    """
    Assignment 2: Auth backed by SQLAlchemy instead of in-memory USERS dict.
    """

    def __init__(self, session_factory=get_session):
        self._session_factory = session_factory

    def login(self, username: str, password: str) -> UserDB:
        """
        Look up the user in the database, verify password, and return the UserDB row.
        """
        with self._session_factory() as session:
            user = (
                session.query(UserDB)
                .filter(UserDB.username == username)
                .one_or_none()
            )

            if user is None:
                raise AuthError("Unknown user.")

            if user.password_hash != _hash(password):
                raise AuthError("Invalid credentials.")

            # session will close, but the user object is still usable
            return user

    def hash_password(self, plain: str) -> str:
        return _hash(plain)

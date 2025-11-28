# cli_orange/orange_services/users_services.py
from typing import Iterable

from cli_orange.domain.errors import DomainError
from .auth import AuthService
from db import get_session
from cli_orange.data.models import UserDB


class UsersService:
    """
    Assignment 2: User CRUD backed by SQLAlchemy.

    Note: We return UserDB objects directly. The rest of the CLI only relies
    on attributes like username, first_name, balance, is_admin, so this works
    without big changes elsewhere.
    """

    def __init__(self, auth: AuthService, session_factory=get_session):
        self.auth = auth
        self._session_factory = session_factory

    def list_all(self) -> Iterable[UserDB]:
        with self._session_factory() as session:
            return session.query(UserDB).all()

    def create(
        self,
        username: str,
        password: str,
        first_name: str,
        last_name: str,
        balance: float = 0.0,
        is_admin: bool = False,
    ) -> UserDB:
        if balance < 0:
            raise DomainError("Balance must be >= 0.")

        with self._session_factory() as session:
            # uniqueness check
            existing = (
                session.query(UserDB)
                .filter(UserDB.username == username)
                .one_or_none()
            )
            if existing:
                raise DomainError("Username already exists.")

            user = UserDB(
                username=username,
                password_hash=self.auth.hash_password(password),
                first_name=first_name,
                last_name=last_name,
                balance=balance,
                is_admin=is_admin,
            )
            session.add(user)
            session.commit()
            session.refresh(user)
            return user

    def delete(self, username: str) -> None:
        if username == "admin":
            raise DomainError("Admin user cannot be deleted.")

        with self._session_factory() as session:
            user = (
                session.query(UserDB)
                .filter(UserDB.username == username)
                .one_or_none()
            )
            if user is None:
                raise DomainError("User not found.")

            session.delete(user)
            session.commit()

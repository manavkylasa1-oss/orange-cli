import pytest

from cli_orange.orange_services.auth import AuthService
from cli_orange.orange_services.users_services import UsersService


def test_register_and_login_success(db_reset):
    auth = AuthService()
    users = UsersService(auth)

    users.create(
        username="manav",
        password="pass123",
        first_name="Manav",
        last_name="K",
        balance=1000.0,
        is_admin=False,
    )

    user = auth.login("manav", "pass123")
    assert user.username == "manav"


def test_login_wrong_password(db_reset):
    auth = AuthService()
    users = UsersService(auth)

    users.create(
        username="manav",
        password="pass123",
        first_name="Manav",
        last_name="K",
        balance=1000.0,
        is_admin=False,
    )

    with pytest.raises(Exception):
        auth.login("manav", "wrongpass")


def test_login_unknown_user(db_reset):
    auth = AuthService()
    with pytest.raises(Exception):
        auth.login("ghost", "pass123")

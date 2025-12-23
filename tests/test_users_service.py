# tests/test_users_service.py

import uuid

from cli_orange.orange_services.auth import AuthService
from cli_orange.orange_services.users_services import UsersService
from db import init_db


def _unique_username(prefix: str = "user") -> str:
    return f"{prefix}_{uuid.uuid4().hex[:8]}"


def setup_module(module):
    """
    Runs once before this module's tests.
    Make sure DB schema exists.
    """
    init_db()


def test_create_user_persists():
    auth = AuthService()
    users = UsersService(auth)

    username = _unique_username("alice")
    users.create(
        username=username,
        password="alicepass",
        first_name="Alice",
        last_name="Smith",
        balance=1500.0,
        is_admin=False,
    )

    # verify via list_all
    all_users = users.list_all()
    found = [u for u in all_users if u.username == username]
    assert len(found) == 1
    u = found[0]
    assert u.username == username
    assert u.balance == 1500.0
    assert not u.is_admin


def test_login_success_and_failure():
    auth = AuthService()
    users = UsersService(auth)

    username = _unique_username("bob")
    users.create(
        username=username,
        password="bobpass",
        first_name="Bob",
        last_name="Jones",
        balance=500.0,
        is_admin=False,
    )

    # success
    user = auth.login(username, "bobpass")
    assert user.username == username

    # wrong password
    try:
        auth.login(username, "wrongpass")
    except Exception as e:
        from cli_orange.domain.errors import AuthError

        assert isinstance(e, AuthError)
    else:
        assert False, "Expected AuthError for wrong password"


def test_delete_user_removes_it():
    auth = AuthService()
    users = UsersService(auth)

    username = _unique_username("charlie")
    users.create(
        username=username,
        password="charliepass",
        first_name="Charlie",
        last_name="Doe",
        balance=100.0,
        is_admin=False,
    )

    # ensure present
    assert any(u.username == username for u in users.list_all())

    # delete
    users.delete(username)

    # ensure gone
    assert not any(u.username == username for u in users.list_all())

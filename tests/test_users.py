import pytest

from cli_orange.orange_services.auth import AuthService
from cli_orange.orange_services.users_services import UsersService


def test_create_and_list_users(db_reset):
    auth = AuthService()
    users = UsersService(auth)

    users.create("u1", "p1", "A", "B", 500.0, False)
    users.create("u2", "p2", "C", "D", 1000.0, True)

    all_users = list(users.list_all())
    usernames = [u.username for u in all_users]

    assert "u1" in usernames
    assert "u2" in usernames


def test_duplicate_username_fails(db_reset):
    auth = AuthService()
    users = UsersService(auth)

    users.create("dup", "p1", "A", "B", 0.0, False)

    with pytest.raises(Exception):
        users.create("dup", "p2", "X", "Y", 0.0, False)

import pytest

from cli_orange.orange_services.auth import AuthService
from cli_orange.orange_services.users_services import UsersService


def test_create_list_get_user(db_reset):
    auth = AuthService()
    svc = UsersService(auth)

    svc.create("u1", "p1", "A", "B", 100.0, False)
    svc.create("u2", "p2", "C", "D", 200.0, True)

    users = list(svc.list_all())
    assert {u.username for u in users} == {"u1", "u2"}

    u1 = svc.get_user("u1")
    assert u1.username == "u1"


def test_update_balance_and_delete(db_reset):
    auth = AuthService()
    svc = UsersService(auth)

    svc.create("u1", "p1", "A", "B", 100.0, False)

    # adjust name if your method is update_balance or set_balance
    svc.update_balance("u1", 350.0)
    assert svc.get_user("u1").balance == 350.0

    svc.delete("u1")
    assert all(u.username != "u1" for u in svc.list_all())


def test_duplicate_username_raises(db_reset):
    auth = AuthService()
    svc = UsersService(auth)

    svc.create("dup", "p1", "A", "B", 0.0, False)

    with pytest.raises(Exception):
        svc.create("dup", "p2", "X", "Y", 0.0, False)

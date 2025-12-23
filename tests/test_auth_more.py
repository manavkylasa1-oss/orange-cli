import pytest

from cli_orange.orange_services.auth import AuthService
from cli_orange.orange_services.users_services import UsersService


def test_login_success_and_failure_paths(db_reset):
    auth = AuthService()
    users = UsersService(auth)

    users.create("manav", "pass123", "M", "K", 100.0, False)

    # success
    user = auth.login("manav", "pass123")
    assert user.username == "manav"

    # wrong password
    with pytest.raises(Exception):
        auth.login("manav", "wrong")

    # unknown user
    with pytest.raises(Exception):
        auth.login("ghost", "x")

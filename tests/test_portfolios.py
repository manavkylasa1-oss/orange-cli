import pytest

from cli_orange.orange_services.portfolio import PortfolioService
from cli_orange.orange_services.auth import AuthService
from cli_orange.orange_services.users_services import UsersService


def test_create_portfolio(db_reset):
    auth = AuthService()
    users = UsersService(auth)
    ps = PortfolioService()

    users.create("u1", "p1", "A", "B", 10000.0, False)

    p = ps.create(owner_username="u1", name="Main", strategy="LongOnly")
    assert p.name == "Main"
    assert p.owner_username == "u1"


def test_buy_and_sell(db_reset):
    auth = AuthService()
    users = UsersService(auth)
    ps = PortfolioService()

    users.create("u2", "p1", "A", "B", 10000.0, False)
    p = ps.create(owner_username="u2", name="P1", strategy="LongOnly")

    ps.buy("u2", p.id, "AAPL", 10, 100)
    ps.sell("u2", p.id, "AAPL", 5, 120)

    txs = ps.list_transactions_for_portfolio("u2", p.id)
    assert len(txs) == 2
    assert {t.tx_type for t in txs} == {"BUY", "SELL"}


def test_sell_more_than_owned_fails(db_reset):
    auth = AuthService()
    users = UsersService(auth)
    ps = PortfolioService()

    users.create("u3", "p1", "A", "B", 10000.0, False)
    p = ps.create(owner_username="u3", name="P1", strategy="LongOnly")

    ps.buy("u3", p.id, "AAPL", 2, 100)

    with pytest.raises(Exception):
        ps.sell("u3", p.id, "AAPL", 5, 100)

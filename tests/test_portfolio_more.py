import pytest

from cli_orange.orange_services.auth import AuthService
from cli_orange.orange_services.users_services import UsersService
from cli_orange.orange_services.portfolio import PortfolioService


def test_portfolio_create_buy_sell_transactions(db_reset):
    auth = AuthService()
    users = UsersService(auth)
    ps = PortfolioService()

    users.create("u1", "p1", "A", "B", 10000.0, False)

    p = ps.create(owner_username="u1", name="Main", strategy="LongOnly")
    assert p.owner_username == "u1"

    # Buy
    ps.buy("u1", p.id, "AAPL", 10, 100)
    # Sell
    ps.sell("u1", p.id, "AAPL", 5, 120)

    txs = ps.list_transactions_for_portfolio("u1", p.id)
    assert len(txs) == 2
    assert {t.tx_type for t in txs} == {"BUY", "SELL"}


def test_portfolio_sell_more_than_holdings_raises(db_reset):
    auth = AuthService()
    users = UsersService(auth)
    ps = PortfolioService()

    users.create("u2", "p1", "A", "B", 10000.0, False)
    p = ps.create(owner_username="u2", name="Main", strategy="LongOnly")

    ps.buy("u2", p.id, "AAPL", 1, 100)

    with pytest.raises(Exception):
        ps.sell("u2", p.id, "AAPL", 5, 100)


def test_portfolio_buy_insufficient_cash_raises(db_reset):
    auth = AuthService()
    users = UsersService(auth)
    ps = PortfolioService()

    users.create("u3", "p1", "A", "B", 50.0, False)
    p = ps.create(owner_username="u3", name="Main", strategy="LongOnly")

    with pytest.raises(Exception):
        ps.buy("u3", p.id, "AAPL", 1, 100)

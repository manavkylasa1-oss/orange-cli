# tests/test_portfolio_service.py

import uuid

from cli_orange.orange_services.auth import AuthService
from cli_orange.orange_services.users_services import UsersService
from cli_orange.orange_services.portfolio import PortfolioService
from cli_orange.domain.errors import DomainError
from db import init_db


def _unique_username() -> str:
    return f"port_user_{uuid.uuid4().hex[:8]}"


def _unique_portfolio_name() -> str:
    return f"pf_{uuid.uuid4().hex[:6]}"


def setup_module(module):
    init_db()


def _create_user_and_services():
    auth = AuthService()
    users = UsersService(auth)
    portfolios = PortfolioService()

    username = _unique_username()
    users.create(
        username=username,
        password="secret",
        first_name="Test",
        last_name="User",
        balance=10_000.0,
        is_admin=False,
    )
    return auth, users, portfolios, username


def test_create_portfolio_and_list_by_owner():
    _, _, portfolios, username = _create_user_and_services()

    name = _unique_portfolio_name()
    pf = portfolios.create(
        owner_username=username,
        name=name,
        strategy="long-term growth",
    )

    assert pf.owner == username
    assert pf.name == name
    assert pf.description == "long-term growth"

    # list_by_owner should include this portfolio
    all_pfs = portfolios.list_by_owner(username)
    ids = [p.id for p in all_pfs]
    assert pf.id in ids


def test_buy_creates_transaction_and_updates_cash():
    _, users, portfolios, username = _create_user_and_services()

    name = _unique_portfolio_name()
    pf = portfolios.create(
        owner_username=username,
        name=name,
        strategy="buy AAPL",
    )

    # grab user object before
    user_before = [u for u in users.list_all() if u.username == username][0]
    start_balance = user_before.balance

    qty = 10
    price = 100.0  # simple number so we can reason: cost = 1000

    portfolios.buy(username, pf.id, "AAPL", qty, price)

    user_after = [u for u in users.list_all() if u.username == username][0]
    assert user_after.balance == start_balance - qty * price

    # portfolio holdings should include AAPL
    pf_after = [p for p in portfolios.list_by_owner(username) if p.id == pf.id][0]
    assert pf_after.aggregated_holdings()["AAPL"] == qty


def test_sell_creates_transaction_and_updates_cash():
    _, users, portfolios, username = _create_user_and_services()

    name = _unique_portfolio_name()
    pf = portfolios.create(
        owner_username=username,
        name=name,
        strategy="trade TSLA",
    )

    # buy first
    portfolios.buy(username, pf.id, "TSLA", 5, 200.0)  # cost = 1000

    user_mid = [u for u in users.list_all() if u.username == username][0]

    # now sell 2 at 250 -> proceeds 500
    portfolios.sell(username, pf.id, "TSLA", 2, 250.0)

    user_after = [u for u in users.list_all() if u.username == username][0]
    # balance should have increased by 500 vs user_mid
    assert user_after.balance == user_mid.balance + 2 * 250.0

    pf_after = [p for p in portfolios.list_by_owner(username) if p.id == pf.id][0]
    assert pf_after.aggregated_holdings()["TSLA"] == 3  # still 3 left


def test_sell_not_enough_holdings_raises():
    _, _, portfolios, username = _create_user_and_services()

    name = _unique_portfolio_name()
    pf = portfolios.create(
        owner_username=username,
        name=name,
        strategy="test error",
    )

    # didn't buy anything -> selling must fail
    try:
        portfolios.sell(username, pf.id, "GOOG", 1, 100.0)
    except Exception as e:
        assert isinstance(e, DomainError)
    else:
        assert False, "Expected DomainError when selling without holdings"

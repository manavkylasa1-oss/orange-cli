# cli_orange/orange_services/portfolio.py
from __future__ import annotations

from typing import Dict, List, Union

from sqlalchemy.orm import Session

from db import get_session
from cli_orange.data.models import (
    UserDB,
    PortfolioDB,
    SecurityDB,
    InvestmentDB,
    TransactionDB,
)
from cli_orange.domain.errors import DomainError
from cli_orange.domain.portfolio import Portfolio
from cli_orange.domain.security import SECURITIES  # static catalog from A1

Number = Union[int, float]


class PortfolioService:
    """
    DB-backed portfolio service.

    - create / list_by_owner / delete manage portfolios
    - buy and sell update investments & user cash
      and insert rows into `transactions`.
    """

    def __init__(self, session_factory=get_session):
        self._session_factory = session_factory

    # ---------- helpers ----------

    def _to_domain(self, p: PortfolioDB) -> Portfolio:
        """Convert a PortfolioDB row (with investments loaded) to domain object."""
        holdings: Dict[str, float] = {}
        for inv in p.investments:
            if inv.security and inv.quantity:
                holdings[inv.security.symbol] = float(inv.quantity)

        return Portfolio(
            id=str(p.id),
            owner=p.user.username,
            name=p.name,
            description=p.description or "",
            holdings=holdings,
        )

    def _get_security_row(self, session: Session, ticker: str) -> SecurityDB:
        """
        Get or create a SecurityDB row for a ticker.
        Uses the static SECURITIES catalog from assignment 1.
        Ensures `price` is never NULL (required by DB).
        """
        ticker = ticker.upper()

        # 1) Check if it already exists in DB
        sec_row = session.query(SecurityDB).filter_by(symbol=ticker).one_or_none()
        if sec_row:
            return sec_row

        # 2) Fallback to static catalog from domain.security
        sec = SECURITIES.get(ticker)
        if not sec:
            raise DomainError(f"Unknown ticker: {ticker}")

        # domain Security should have issuer + price
        price = float(getattr(sec, "price", 0.0))

        sec_row = SecurityDB(
            symbol=ticker,
            name=sec.issuer,
            type="EQUITY",
            price=price,
        )
        session.add(sec_row)
        session.flush()  # assign id
        return sec_row

    def _get_or_create_investment(
        self,
        session: Session,
        portfolio: PortfolioDB,
        security: SecurityDB,
    ) -> InvestmentDB:
        inv = (
            session.query(InvestmentDB)
            .filter_by(portfolio_id=portfolio.id, security_id=security.id)
            .one_or_none()
        )
        if inv:
            return inv

        inv = InvestmentDB(
            portfolio=portfolio,
            security=security,
            quantity=0.0,
            avg_price=0.0,
        )
        session.add(inv)
        session.flush()
        return inv

    # ---------- portfolio CRUD ----------

    def list_by_owner(self, owner_username: str) -> List[Portfolio]:
        """All portfolios for a given username."""
        with self._session_factory() as session:
            q = (
                session.query(PortfolioDB)
                .join(UserDB)
                .filter(UserDB.username == owner_username)
            )
            db_rows = q.all()
            # force-load investments & securities so _to_domain can use them
            for p in db_rows:
                _ = p.investments  # touch relationship

            return [self._to_domain(p) for p in db_rows]

    def create(self, owner_username: str, name: str, strategy: str) -> Portfolio:
        """
        Create a new portfolio for the given user.

        `strategy` from the CLI is stored as `description` in the DB,
        but exposed back to the caller as `Portfolio.description`.
        """
        if not name.strip():
            raise DomainError("Portfolio name is required.")

        with self._session_factory() as session:
            user = (
                session.query(UserDB)
                .filter_by(username=owner_username)
                .one_or_none()
            )
            if not user:
                raise DomainError("Owner user not found.")

            p = PortfolioDB(
                name=name.strip(),
                description=strategy.strip(),
                user=user,
            )
            session.add(p)
            session.commit()
            session.refresh(p)

            # force-load investments for _to_domain
            _ = p.investments
            return self._to_domain(p)

    def delete(self, owner_username: str, portfolio_id: Union[str, int]) -> None:
        """Delete a portfolio (and its investments/transactions) for a user."""
        with self._session_factory() as session:
            pid = int(portfolio_id)
            p = (
                session.query(PortfolioDB)
                .join(UserDB)
                .filter(UserDB.username == owner_username, PortfolioDB.id == pid)
                .one_or_none()
            )
            if not p:
                raise DomainError("Portfolio not found for this user.")

            session.delete(p)
            session.commit()

    # ---------- trading (creates TransactionDB rows) ----------

    def buy(
        self,
        owner_username: str,
        portfolio_id: Union[str, int],
        ticker: str,
        qty: Number,
        price: Number,
    ) -> None:
        """Execute a BUY: update cash, holdings, and insert a transaction."""
        if qty <= 0:
            raise DomainError("Quantity must be positive.")
        if price < 0:
            raise DomainError("Price cannot be negative.")

        with self._session_factory() as session:
            user = (
                session.query(UserDB)
                .filter_by(username=owner_username)
                .with_for_update()
                .one_or_none()
            )
            if not user:
                raise DomainError("User not found.")

            pid = int(portfolio_id)
            portfolio = (
                session.query(PortfolioDB)
                .filter_by(id=pid, user_id=user.id)
                .one_or_none()
            )
            if not portfolio:
                raise DomainError("Portfolio not found for this user.")

            ticker = ticker.upper()
            security_row = self._get_security_row(session, ticker)
            investment = self._get_or_create_investment(session, portfolio, security_row)

            cost = float(qty) * float(price)
            if user.balance < cost:
                raise DomainError("Insufficient cash balance.")

            # update cash
            user.balance -= cost

            # update investment qty + avg price
            old_qty = float(investment.quantity)
            new_qty = old_qty + float(qty)
            if new_qty <= 0:
                investment.quantity = 0.0
                investment.avg_price = 0.0
            else:
                investment.avg_price = (
                    (old_qty * float(investment.avg_price) + cost) / new_qty
                )
                investment.quantity = new_qty

            # log transaction
            tx = TransactionDB(
                user_id=user.id,
                portfolio_id=portfolio.id,
                security_id=security_row.id,
                investment=investment,
                tx_type="BUY",
                quantity=float(qty),
                price=float(price),
            )
            session.add(tx)
            session.commit()

    def sell(
        self,
        owner_username: str,
        portfolio_id: Union[str, int],
        ticker: str,
        qty: Number,
        price: Number,
    ) -> None:
        """Execute a SELL: update cash, holdings, and insert a transaction."""
        if qty <= 0:
            raise DomainError("Quantity must be positive.")
        if price < 0:
            raise DomainError("Price cannot be negative.")

        with self._session_factory() as session:
            user = (
                session.query(UserDB)
                .filter_by(username=owner_username)
                .with_for_update()
                .one_or_none()
            )
            if not user:
                raise DomainError("User not found.")

            pid = int(portfolio_id)
            portfolio = (
                session.query(PortfolioDB)
                .filter_by(id=pid, user_id=user.id)
                .one_or_none()
            )
            if not portfolio:
                raise DomainError("Portfolio not found for this user.")

            ticker = ticker.upper()
            security_row = self._get_security_row(session, ticker)

            investment = (
                session.query(InvestmentDB)
                .filter_by(portfolio_id=portfolio.id, security_id=security_row.id)
                .one_or_none()
            )
            if not investment or float(investment.quantity) < float(qty):
                raise DomainError("Not enough holdings to sell.")

            proceeds = float(qty) * float(price)

            # update cash
            user.balance += proceeds

            # update holdings
            investment.quantity = float(investment.quantity) - float(qty)
            if investment.quantity <= 0:
                investment.quantity = 0.0
                investment.avg_price = 0.0

            # log transaction
            tx = TransactionDB(
                user_id=user.id,
                portfolio_id=portfolio.id,
                security_id=security_row.id,
                investment=investment,
                tx_type="SELL",
                quantity=float(qty),
                price=float(price),
            )
            session.add(tx)
            session.commit()

    def list_transactions_for_portfolio(
        self,
        owner_username: str,
        portfolio_id: Union[str, int],
    ):
        """
        Return transaction history for a given user's portfolio
        as a list of simple tuples ready for the CLI table:

        (timestamp_str, ticker, type, quantity_str, price_str)
        """
        with self._session_factory() as session:
            user = (
                session.query(UserDB)
                .filter_by(username=owner_username)
                .one_or_none()
            )
            if not user:
                raise DomainError("User not found.")

            pid = int(portfolio_id)

            # join with SecurityDB so we can show ticker symbol
            txs = (
                session.query(TransactionDB)
                .join(SecurityDB, TransactionDB.security_id == SecurityDB.id)
                .filter(
                    TransactionDB.user_id == user.id,
                    TransactionDB.portfolio_id == pid,
                )
                .order_by(TransactionDB.timestamp.desc())
                .all()
            )

            rows = []
            for tx in txs:
                ticker = tx.security.symbol if tx.security else "?"
                ts_str = tx.timestamp.strftime("%Y-%m-%d %H:%M:%S")
                rows.append(
                    (
                        ts_str,
                        ticker,
                        tx.tx_type,
                        f"{tx.quantity:.2f}",
                        f"{tx.price:.2f}",
                    )
                )
            return rows

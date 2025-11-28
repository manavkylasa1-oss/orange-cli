# cli_orange/main.py

from __future__ import annotations

import re
from typing import List, Tuple

from rich.console import Console

from db import init_db
from cli_orange.cli.menu_printer import MenuPrinter
from cli_orange.cli.constants import (
    MENUS,
    LOGIN_MENU,
    MAIN_MENU,
    MANAGE_USERS,
    MANAGE_PORTFOLIOS,
    MARKETPLACE,
)
from cli_orange.domain.errors import DomainError, AuthError
from cli_orange.orange_services.auth import AuthService
from cli_orange.orange_services.users_services import UsersService
from cli_orange.orange_services.portfolio import PortfolioService
from cli_orange.domain.security import SECURITIES  # static catalog only


console = Console()


# ---------- helpers ----------
def _parse_tickers(line: str) -> List[str]:
    """Split 'AAPL, msft tsla' into ['AAPL','MSFT','TSLA']."""
    return [tok.upper() for tok in re.split(r"[,\s]+", line.strip()) if tok]


def _resolve_portfolio_id(
    portfolios_service: PortfolioService, owner_username: str, pid_or_name: str
) -> str:
    """Accept either a portfolio ID or an exact portfolio Name; return the ID."""
    for p in portfolios_service.list_by_owner(owner_username):
        if p.id == pid_or_name or p.name == pid_or_name:
            return p.id
    raise DomainError("Portfolio not found.")


def _get_market_price(ticker: str) -> float:
    sec = SECURITIES.get(ticker.upper())
    if not sec:
        raise DomainError(f"Unknown ticker: {ticker}")
    # sec is a Security object (ticker, issuer, price)
    return float(getattr(sec, "price", 0.0))


def _catalog_rows_with_price() -> List[Tuple[str, str, str]]:
    """Rows for 'Ticker / Name / Price' table from SECURITIES."""
    rows: List[Tuple[str, str, str]] = []
    for t, s in SECURITIES.items():
        issuer = getattr(s, "issuer", str(s))
        price = getattr(s, "price", 0.0)
        rows.append((t, issuer, f"{float(price):.2f}"))
    return rows


def _collect_orders_per_ticker(
    ui: MenuPrinter, tickers: List[str]
) -> List[Tuple[str, float, float, float]]:
    """
    For each ticker, ask for quantity; use fixed market price.
    Returns a list of (ticker, qty, price, cost).
    """
    orders: List[Tuple[str, float, float, float]] = []
    for t in tickers:
        qty = ui.ask_float(f"Quantity for {t}", minimum=0.0001)
        price = _get_market_price(t)  # fixed price from market
        cost = round(qty * price, 2)
        orders.append((t, qty, price, cost))
    return orders


# ---------- app ----------
def run():
    # Make sure tables exist and DB is ready
    init_db()

    ui = MenuPrinter(MENUS, console)
    auth = AuthService()
    users = UsersService(auth)
    portfolios = PortfolioService()

    # --------- seed admin user in the DB if missing ----------
    # We try to login; if it fails, we create the admin account.
    try:
        auth.login("admin", "adminpass")
    except AuthError:
        users.create(
            "admin",
            "adminpass",
            "Admin",
            "User",
            balance=1000.0,
            is_admin=True,
        )
        console.print("[green]Seeded default admin user (admin/adminpass).[/green]")

    logged_in = None
    current = LOGIN_MENU

    while True:
        try:
            # ---------------- LOGIN / SIGN-UP ----------------
            if current == LOGIN_MENU:
                ui.clear()
                ui.header("Portfolio CLI")
                ui.print_menu(LOGIN_MENU)
                c = ui.ask_text("> ")

                if c == "0":
                    ui.info("Bye!")
                    break

                elif c == "1":  # admin login
                    username = ui.ask_text("Username")
                    password = ui.ask_password("Password")
                    try:
                        user = auth.login(username, password)
                        if not user.is_admin:
                            ui.error("This account is not an admin. Use 'User login'.")
                            ui.pause()
                            continue
                        logged_in = user
                        ui.success(f"Welcome, {user.first_name}!")
                        current = MAIN_MENU
                    except AuthError as e:
                        ui.error(str(e))
                        ui.pause()
                    continue

                elif c == "2":  # user login
                    username = ui.ask_text("Username")
                    password = ui.ask_password("Password")
                    try:
                        user = auth.login(username, password)
                        logged_in = user
                        ui.success(f"Welcome, {user.first_name}!")
                        current = MAIN_MENU
                    except AuthError as e:
                        ui.error(str(e))
                        ui.pause()
                    continue

                elif c == "3":  # sign-up
                    ui.header("Create your account")
                    uname = ui.ask_text("Choose a username")
                    if uname == "admin":
                        ui.error("Username 'admin' is reserved.")
                        ui.pause()
                        continue
                    pwd = ui.ask_password("Choose a password")
                    fn = ui.ask_text("First name")
                    ln = ui.ask_text("Last name")
                    bal = ui.ask_float("Initial cash balance", minimum=0.0)

                    try:
                        new_user = users.create(
                            uname, pwd, fn, ln, bal, is_admin=False
                        )
                        ui.success("Account created.")

                        # create first portfolio?
                        if (
                            ui.ask_text("Create your first portfolio now? (y/n)")
                            .lower()
                            .startswith("y")
                        ):
                            name = ui.ask_text("Portfolio name")
                            strat = ui.ask_text("Strategy (free text)")
                            created_portfolio = portfolios.create(
                                new_user.username, name=name, strategy=strat
                            )
                            ui.success(f"Created portfolio {created_portfolio.id}.")

                            # add securities right away (per-ticker qty, fixed market price)
                            batch: List[Tuple[str, float, float, float]] = []
                            if (
                                ui.ask_text("Add securities now? (y/n)")
                                .lower()
                                .startswith("y")
                            ):
                                while True:
                                    ui.print_table(
                                        "Marketplace",
                                        ["Ticker", "Name", "Price"],
                                        _catalog_rows_with_price(),
                                    )
                                    tickers_line = ui.ask_text(
                                        "Ticker(s) (space/comma separated)"
                                    )
                                    tickers = _parse_tickers(tickers_line)
                                    if not tickers:
                                        ui.warn("No tickers provided.")
                                        ui.pause()
                                        break

                                    orders = _collect_orders_per_ticker(
                                        ui, tickers
                                    )
                                    for t, qty, price, cost in orders:
                                        try:
                                            portfolios.buy(
                                                new_user.username,
                                                created_portfolio.id,
                                                t,
                                                qty,
                                                price,
                                            )
                                            ui.success(
                                                f"Purchase completed: {t} x {qty} @ {price:.2f}"
                                            )
                                            batch.append((t, qty, price, cost))
                                        except DomainError as e:
                                            ui.error(f"{t}: {e}")
                                    if (
                                        not ui.ask_text(
                                            "Add another security? (y/n)"
                                        )
                                        .lower()
                                        .startswith("y")
                                    ):
                                        break

                            if batch:
                                total = sum(c for *_, c in batch)
                                ui.print_table(
                                    "Initial Purchase Allocation",
                                    ["Ticker", "Qty", "Price", "Cost"],
                                    [
                                        (t, q, f"{p:.2f}", f"{c:.2f}")
                                        for (t, q, p, c) in batch
                                    ],
                                )
                                ui.info(f"Total spent: {total:.2f}")
                                ui.info(f"Cash balance: {new_user.balance:.2f}")
                                ui.pause()

                        # auto-login
                        logged_in = new_user
                        ui.success(f"Welcome, {new_user.first_name}!")
                        current = MAIN_MENU

                    except DomainError as e:
                        ui.error(str(e))
                        ui.pause()
                    continue

                else:
                    ui.warn("Invalid option.")
                    ui.pause()
                    continue

            # ---------------- MAIN MENU ----------------
            ui.clear()
            ui.header("Portfolio CLI")
            ui.print_menu(MAIN_MENU)
            c = ui.ask_text("> ")

            if c == "0":
                ui.info("Goodbye!")
                break

            # Manage Users (ADMIN ONLY)
            elif c == "1":
                if not logged_in.is_admin:
                    ui.error("Admins only.")
                    if (
                        ui.ask_text("Switch to Admin login now? (y/n)")
                        .lower()
                        .startswith("y")
                    ):
                        logged_in = None
                        current = LOGIN_MENU
                    else:
                        ui.pause()
                    continue

                while True:
                    ui.clear()
                    ui.header("Manage Users")
                    ui.print_menu(MANAGE_USERS)
                    sub = ui.ask_text("> ")
                    if sub == "9":
                        break

                    elif sub == "1":  # view users
                        rows = [
                            (
                                u.username,
                                u.first_name,
                                u.last_name,
                                f"{u.balance:.2f}",
                                "Y" if u.is_admin else "N",
                            )
                            for u in users.list_all()
                        ]
                        ui.print_table(
                            "Users",
                            ["Username", "First", "Last", "Balance", "Admin"],
                            rows,
                        )
                        ui.pause()

                    elif sub == "2":  # create user
                        uname = ui.ask_text("New username")
                        if uname == "admin":
                            ui.error("Use a different username.")
                            ui.pause()
                            continue
                        pwd = ui.ask_password("New password")
                        fn = ui.ask_text("First name")
                        ln = ui.ask_text("Last name")
                        bal = ui.ask_float("Starting balance", minimum=0.0)
                        try:
                            users.create(
                                uname,
                                pwd,
                                fn,
                                ln,
                                bal,
                                is_admin=False,
                            )
                            ui.success("User created.")
                        except DomainError as e:
                            ui.error(str(e))
                        ui.pause()

                    elif sub == "3":  # delete user
                        uname = ui.ask_text("Username to delete")
                        try:
                            users.delete(uname)
                            ui.success("User deleted.")
                        except DomainError as e:
                            ui.error(str(e))
                        ui.pause()

                    else:
                        ui.warn("Invalid option.")
                        ui.pause()

            # Manage Portfolios
            elif c == "2":
                while True:
                    ui.clear()
                    ui.header("Manage Portfolios")
                    ui.print_menu(MANAGE_PORTFOLIOS)
                    sub = ui.ask_text("> ")
                    if sub == "9":
                        break

                    elif sub == "1":  # view my portfolios
                        rows = []
                        for p in portfolios.list_by_owner(logged_in.username):
                            holdings = (
                                "\n".join(
                                    f"{t}: {q}" for t, q in p.holdings.items()
                                )
                                or "-"
                            )
                            rows.append((p.name, p.strategy, holdings, p.id))
                        ui.print_table(
                            "Your Portfolios",
                            ["Name", "Strategy", "Holdings", "ID"],
                            rows,
                        )
                        ui.pause()

                    elif sub == "2":  # create new portfolio
                        name = ui.ask_text("Portfolio name")
                        strat = ui.ask_text("Strategy")
                        p = portfolios.create(
                            owner_username=logged_in.username,
                            name=name,
                            strategy=strat,
                        )
                        ui.success(f"Created portfolio {p.id}.")

                        # offer to add securities now (per-ticker qty, fixed market price)
                        if (
                            ui.ask_text("Add securities now? (y/n)")
                            .lower()
                            .startswith("y")
                        ):
                            add_batch: List[Tuple[str, float, float, float]] = []
                            while True:
                                ui.print_table(
                                    "Marketplace",
                                    ["Ticker", "Name", "Price"],
                                    _catalog_rows_with_price(),
                                )
                                tickers_line = ui.ask_text(
                                    "Ticker(s) (space/comma separated)"
                                )
                                tickers = _parse_tickers(tickers_line)
                                if not tickers:
                                    ui.warn("No tickers provided.")
                                    ui.pause()
                                    break

                                orders = _collect_orders_per_ticker(
                                    ui, tickers
                                )
                                for t, qty, price, cost in orders:
                                    try:
                                        portfolios.buy(
                                            logged_in.username,
                                            p.id,
                                            t,
                                            qty,
                                            price,
                                        )
                                        ui.success(
                                            f"Purchase completed: {t} x {qty} @ {price:.2f}"
                                        )
                                        add_batch.append((t, qty, price, cost))
                                    except DomainError as e:
                                        ui.error(f"{t}: {e}")
                                if (
                                    not ui.ask_text("Add another? (y/n)")
                                    .lower()
                                    .startswith("y")
                                ):
                                    break

                            if add_batch:
                                total = sum(c for *_, c in add_batch)
                                ui.print_table(
                                    f"Purchases for {p.name}",
                                    ["Ticker", "Qty", "Price", "Cost"],
                                    [
                                        (t, q, f"{pr:.2f}", f"{c:.2f}")
                                        for (t, q, pr, c) in add_batch
                                    ],
                                )
                                ui.info(f"Total spent: {total:.2f}")
                                ui.info(f"Cash balance: {logged_in.balance:.2f}")

                        ui.pause()

                    elif sub == "3":  # delete portfolio
                        pid_or_name = ui.ask_text("Portfolio name or ID")
                        try:
                            pid = _resolve_portfolio_id(
                                portfolios, logged_in.username, pid_or_name
                            )
                            portfolios.delete(
                                owner_username=logged_in.username,
                                portfolio_id=pid,
                            )
                            ui.success("Portfolio deleted.")
                        except DomainError as e:
                            ui.error(str(e))
                        ui.pause()

                    elif sub == "4":  # sell / liquidate
                        pid_or_name = ui.ask_text("Portfolio name or ID")
                        try:
                            pid = _resolve_portfolio_id(
                                portfolios, logged_in.username, pid_or_name
                            )
                        except DomainError as e:
                            ui.error(str(e))
                            ui.pause()
                            continue
                        ticker = ui.ask_text("Ticker").upper()
                        qty = ui.ask_float("Quantity to sell", minimum=0.0001)
                        price = ui.ask_float(
                            "Sale price", minimum=0.0
                        )  # you can fix to market if desired
                        try:
                            portfolios.sell(
                                logged_in.username, pid, ticker, qty, price
                            )
                            ui.success("Sale completed.")
                            ui.info(f"Cash balance: {logged_in.balance:.2f}")
                        except DomainError as e:
                            ui.error(str(e))
                        ui.pause()

                    elif sub == "5":  # 🔥 view transaction history
                        pid_or_name = ui.ask_text("Portfolio name or ID")
                        try:
                            pid = _resolve_portfolio_id(
                                portfolios, logged_in.username, pid_or_name
                            )
                        except DomainError as e:
                            ui.error(str(e))
                            ui.pause()
                            continue

                        try:
                            rows = portfolios.list_transactions_for_portfolio(
                                logged_in.username,
                                pid,
                            )
                            if not rows:
                                ui.info("No transactions found for this portfolio yet.")
                            else:
                                ui.print_table(
                                    "Transaction History",
                                    ["Timestamp", "Ticker", "Type", "Qty", "Price"],
                                    rows,
                                )
                        except DomainError as e:
                            ui.error(str(e))
                        ui.pause()

                    else:
                        ui.warn("Invalid option.")
                        ui.pause()

            # Marketplace
            elif c == "3":
                while True:
                    ui.clear()
                    ui.header("Marketplace")
                    ui.print_menu(MARKETPLACE)
                    sub = ui.ask_text("> ")
                    if sub == "9":
                        break

                    elif sub == "1":  # view catalog with price
                        ui.print_table(
                            "Marketplace",
                            ["Ticker", "Name", "Price"],
                            _catalog_rows_with_price(),
                        )
                        ui.pause()

                    elif sub == "2":  # place purchase order (per-ticker qty) at fixed market price
                        pid_or_name = ui.ask_text("Portfolio name or ID")
                        try:
                            pid = _resolve_portfolio_id(
                                portfolios, logged_in.username, pid_or_name
                            )
                        except DomainError as e:
                            ui.error(str(e))
                            ui.pause()
                            continue

                        session_batch: List[Tuple[str, float, float, float]] = []
                        while True:
                            ui.print_table(
                                "Marketplace",
                                ["Ticker", "Name", "Price"],
                                _catalog_rows_with_price(),
                            )
                            tickers_line = ui.ask_text(
                                "Ticker(s) (space/comma separated)"
                            )
                            tickers = _parse_tickers(tickers_line)
                            if not tickers:
                                ui.warn("No tickers provided.")
                                ui.pause()
                                break

                            orders = _collect_orders_per_ticker(
                                ui, tickers
                            )
                            for t, qty, price, cost in orders:
                                try:
                                    portfolios.buy(
                                        logged_in.username,
                                        pid,
                                        t,
                                        qty,
                                        price,
                                    )
                                    ui.success(
                                        f"Purchase completed: {t} x {qty} @ {price:.2f}"
                                    )
                                    session_batch.append((t, qty, price, cost))
                                except DomainError as e:
                                    ui.error(f"{t}: {e}")
                            if (
                                not ui.ask_text(
                                    "Add another security? (y/n)"
                                )
                                .lower()
                                .startswith("y")
                            ):
                                break

                        if session_batch:
                            total = sum(c for *_, c in session_batch)
                            ui.print_table(
                                "Purchase Allocation",
                                ["Ticker", "Qty", "Price", "Cost"],
                                [
                                    (t, q, f"{p:.2f}", f"{c:.2f}")
                                    for (t, q, p, c) in session_batch
                                ],
                            )
                            ui.info(f"Total spent: {total:.2f}")
                            ui.info(f"Cash balance: {logged_in.balance:.2f}")
                            ui.pause()

                    else:
                        ui.warn("Invalid option.")
                        ui.pause()

            else:
                ui.warn("Invalid option.")
                ui.pause()

        except (DomainError, AuthError) as e:
            console.print(f"[red]Error:[/red] {e}")
            ui.pause()
        except KeyboardInterrupt:
            console.print("\n[yellow]Interrupted. Bye![/yellow]")
            break
        except Exception as e:
            console.print(f"[bold red]Unexpected error:[/bold red] {e}")
            ui.pause()

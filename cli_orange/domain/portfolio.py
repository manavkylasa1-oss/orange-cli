# cli_orange/domain/portfolio.py
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Dict

from .investment import Investment

@dataclass
class Portfolio:
    id: str
    owner: str              # username
    name: str
    description: str        # NEW: required by spec
    holdings: List[Investment] = field(default_factory=list)  # NEW: list of Investment

    # --- helper methods used by services/CLI ---

    def total_quantity(self, ticker: str) -> float:
        t = ticker.upper()
        return sum(inv.quantity for inv in self.holdings if inv.ticker == t)

    def has(self, ticker: str, qty: float) -> bool:
        return self.total_quantity(ticker) >= qty

    def add(self, ticker: str, qty: float, price: float) -> None:
        """
        qty > 0  -> buy  (append a new lot)
        qty < 0  -> sell (reduce lots FIFO-style)
        """
        t = ticker.upper()

        if qty > 0:
            self.holdings.append(Investment(ticker=t, quantity=qty, purchase_price=price))
            return

        # selling: reduce quantity across existing lots
        remaining = -qty  # positive amount to remove
        for inv in list(self.holdings):
            if inv.ticker != t:
                continue
            if remaining <= 0:
                break

            if inv.quantity > remaining:
                inv.quantity -= remaining
                remaining = 0
            else:
                remaining -= inv.quantity
                self.holdings.remove(inv)

        # in theory remaining should be 0 because PortfolioService.sell
        # checks `has` before calling this

    def aggregated_holdings(self) -> Dict[str, float]:
        """Convenience for the CLI: ticker -> total quantity."""
        out: Dict[str, float] = {}
        for inv in self.holdings:
            out[inv.ticker] = out.get(inv.ticker, 0.0) + inv.quantity
        return out

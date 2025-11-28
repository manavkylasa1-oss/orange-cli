# cli_orange/domain/portfolio.py
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict


@dataclass
class Portfolio:
    """
    Domain Portfolio object used by services and tests.

    Tests expect:
      - .owner         -> username string
      - .name          -> portfolio name
      - .description   -> free-text strategy/description
      - .holdings      -> dict[ticker -> quantity]

    The CLI code sometimes refers to .strategy and .owner_username,
    so we provide read-only properties for those names too.
    """

    id: str
    owner: str
    name: str
    description: str
    holdings: Dict[str, float] = field(default_factory=dict)

    # --- compatibility helpers for existing code ---

    @property
    def owner_username(self) -> str:
        """Alias used by some older code."""
        return self.owner

    @property
    def strategy(self) -> str:
        """Alias so main.py can use p.strategy."""
        return self.description

    # --- small helpers used in services/tests ---

    def total_quantity(self, ticker: str) -> float:
        """Return total quantity for a given ticker (case-insensitive)."""
        t = ticker.upper()
        return float(self.holdings.get(t, 0.0))

    def has(self, ticker: str, qty: float) -> bool:
        """Return True if the portfolio has at least `qty` of `ticker`."""
        return self.total_quantity(ticker) >= qty

    def aggregated_holdings(self) -> Dict[str, float]:
        """
        Return a copy of the holdings mapping.

        Tests call this to assert on per-ticker quantities. If, in the
        future, holdings need to be computed from multiple rows or a
        different source, that logic can live here without breaking
        callers.
        """
        # shallow copy so callers don't accidentally mutate internal state
        return dict(self.holdings)

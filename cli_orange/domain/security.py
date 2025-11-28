# cli_orange/domain/security.py
from dataclasses import dataclass


@dataclass(frozen=True)
class Security:
    ticker: str
    issuer: str
    price: float


# 🔹 Static catalog used by the CLI (Assignment 1 behaviour)
# We also use this to seed the `securities` table in Assignment 2.
SECURITIES = {
    "AAPL": Security("AAPL", "Apple Inc.", 190.00),
    "MSFT": Security("MSFT", "Microsoft Corp.", 360.00),
    "GOOG": Security("GOOG", "Alphabet Inc.", 140.00),
    "TSLA": Security("TSLA", "Tesla Inc.", 220.00),
    "AMZN": Security("AMZN", "Amazon.com Inc.", 130.00),
}

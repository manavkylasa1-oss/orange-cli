from dataclasses import dataclass

@dataclass
class Investment:
    ticker: str
    quantity: float
    purchase_price: float

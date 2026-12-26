"""Shared data model. Every scraper returns a list of Offer."""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Optional

# Component categories used across scrapers, compatibility engine and UI.
CATEGORIES = {
    "cpu": "Processador",
    "gpu": "Placa gráfica",
    "motherboard": "Motherboard",
    "ram": "Memória RAM",
    "storage": "Armazenamento",
    "psu": "Fonte de alimentação",
    "case": "Caixa",
    "cooler": "Cooler CPU",
}


@dataclass
class Offer:
    source: str              # scraper id, e.g. "pcdiga", "olx"
    url: str                 # canonical product/listing URL (unique key)
    title: str
    price: float             # EUR, VAT included
    category: str            # one of CATEGORIES
    condition: str = "new"   # "new" | "used"
    in_stock: Optional[bool] = None
    old_price: Optional[float] = None   # strike-through price shown by the shop, if any
    image: Optional[str] = None
    location: Optional[str] = None      # used marketplaces: city/district
    query: Optional[str] = None         # search query that found it
    specs: dict = field(default_factory=dict)  # filled by compat.extract_specs

    def to_dict(self) -> dict:
        return asdict(self)

"""Globaldata (https://www.globaldata.pt) - Salesforce Commerce Cloud.

Server-rendered search page /search?q=... ; each result is a
div[data-pid] > div.product-tile. Price (VAT incl.) is in
.price .sales .value[content]; the strike-through "PVPR" in
.price .sales-original .list .value[content]; stock in
.product-availability[data-available].

Note: robots.txt lists /search as Disallow; we only fetch one page per
query at a low rate for personal price tracking.
"""
from __future__ import annotations

import logging
from typing import Optional
from urllib.parse import quote_plus, urljoin

from bs4 import BeautifulSoup

from ..models import Offer
from .base import Scraper, parse_price, register

log = logging.getLogger("pcbuilder.scrapers")

BASE = "https://www.globaldata.pt"
IN_STOCK = {"in-stock", "few-units-left"}
OUT_STOCK = {"out-of-stock"}


@register
class Globaldata(Scraper):
    id = "globaldata"
    name = "Globaldata"

    def search(self, query: str, category: str) -> list[Offer]:
        try:
            r = self.get(f"{BASE}/search?q={quote_plus(query)}")
            if r is None:
                return []
            soup = BeautifulSoup(r.content, "lxml")
            offers: list[Offer] = []
            seen: set[str] = set()
            for prod in soup.select("div[data-pid]"):
                tile = prod.select_one("div.product-tile")
                if not tile:
                    continue
                o = self._parse_tile(tile, query, category)
                if o and o.url not in seen:
                    seen.add(o.url)
                    offers.append(o)
                if len(offers) >= 30:
                    break
            return offers
        except Exception as e:  # never raise
            log.warning("%s: search failed for %r: %s", self.id, query, e)
            return []

    def _parse_tile(self, tile, query: str, category: str) -> Optional[Offer]:
        a = tile.select_one(".pdp-link a[href]") or tile.select_one("a[href]")
        if not a:
            return None
        title = a.get_text(" ", strip=True) or tile.get("aria-label", "")
        price = self._value(tile.select_one(".price .sales .value"))
        if not title or not price:
            return None
        old = self._value(tile.select_one(".price .sales-original .list .value")
                          or tile.select_one(".price .list .value"))
        if old is not None and old <= price:
            old = None
        avail = tile.select_one(".product-availability[data-available]")
        in_stock = None
        if avail:
            st = avail.get("data-available", "")
            in_stock = True if st in IN_STOCK else False if st in OUT_STOCK else None
        img = tile.select_one(".image-container img")
        return Offer(
            source=self.id,
            url=urljoin(BASE, a["href"]).split("?")[0],
            title=title,
            price=price,
            category=category,
            condition="new",
            in_stock=in_stock,
            old_price=old,
            image=img.get("src") if img else None,
            query=query,
        )

    @staticmethod
    def _value(el) -> Optional[float]:
        if el is None:
            return None
        return parse_price(el.get("content")) or parse_price(el.get_text())

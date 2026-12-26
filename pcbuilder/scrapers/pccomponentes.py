"""PcComponentes Portugal (https://www.pccomponentes.pt).

The search page /search/?query=... is server-rendered. Each result is an
<a data-product-id ...> card carrying data-product-name / -price / -seller /
-condition attributes; the strike-through price is in
[class*=crossedOutPrice]. Stock comes from the page's JSON-LD ItemList
(script#microdata-product-list-script), matched by URL.

The site sits behind Cloudflare. Plain requests currently get a 200; if it
starts serving a challenge ("Just a moment...") we log and return [].
"""
from __future__ import annotations

import json
import logging
from typing import Optional
from urllib.parse import quote, urljoin

from bs4 import BeautifulSoup

from ..models import Offer
from .base import Scraper, parse_price, register

log = logging.getLogger("pcbuilder.scrapers")

BASE = "https://www.pccomponentes.pt"


@register
class PcComponentes(Scraper):
    id = "pccomponentes"
    name = "PcComponentes"
    min_delay = 4.0  # Cloudflare answers 403/429 when requests come faster

    def search(self, query: str, category: str) -> list[Offer]:
        try:
            r = self.get(f"{BASE}/search/?query={quote(query)}")
            if r is None:
                return []
            soup = BeautifulSoup(r.content, "lxml")  # bytes: let bs4 detect utf-8
            title = soup.title.get_text() if soup.title else ""
            if "Just a moment" in title:
                log.warning("%s: Cloudflare challenge, skipping", self.id)
                return []
            ld = self._ld_items(soup)
            offers: list[Offer] = []
            seen: set[str] = set()
            for card in soup.select("a[data-product-id][href]"):
                o = self._parse_card(card, ld, query, category)
                if o and o.url not in seen:
                    seen.add(o.url)
                    offers.append(o)
                if len(offers) >= 30:
                    break
            if not offers and ld:  # layout changed: fall back to JSON-LD only
                for url, it in ld.items():
                    p = parse_price(str((it.get("offers") or {}).get("price")))
                    if p and it.get("name"):
                        offers.append(Offer(source=self.id, url=url, title=it["name"],
                                            price=p, category=category,
                                            in_stock=self._ld_stock(it),
                                            image=it.get("image"), query=query))
                offers = offers[:30]
            return offers
        except Exception as e:  # never raise
            log.warning("%s: search failed for %r: %s", self.id, query, e)
            return []

    @staticmethod
    def _ld_items(soup) -> dict[str, dict]:
        out: dict[str, dict] = {}
        tag = soup.find("script", id="microdata-product-list-script")
        if not tag or not tag.string:
            return out
        try:
            data = json.loads(tag.string)
        except ValueError:
            return out
        for el in data.get("itemListElement", []):
            it = el.get("item") or {}
            if it.get("url"):
                out[it["url"].split("?")[0]] = it
        return out

    @staticmethod
    def _ld_stock(it: dict) -> Optional[bool]:
        av = str((it.get("offers") or {}).get("availability", ""))
        if not av:
            return None
        return av.endswith("InStock") or av.endswith("LimitedAvailability")

    def _parse_card(self, card, ld: dict, query: str, category: str) -> Optional[Offer]:
        cond = (card.get("data-product-condition") or "new").lower()
        if cond != "new":   # skip refurbished/used variants; this scraper is "new"
            return None
        url = urljoin(BASE, card["href"]).split("?")[0]
        title_el = card.select_one("h3")
        title = card.get("data-product-name") or (title_el.get_text(strip=True) if title_el else "")
        price = parse_price(card.get("data-product-price"))
        if price is None:
            pe = card.select_one('[data-e2e="price-card"]') or card.select_one('[class*="sale-"]')
            price = parse_price(pe.get_text()) if pe else None
        if not title or not price:
            return None
        old_el = card.select_one('[class*="crossedOutPrice"]')
        old = parse_price(old_el.get_text()) if old_el else None
        if old is not None and old <= price:
            old = None
        it = ld.get(url)
        in_stock = self._ld_stock(it) if it else None
        img = card.select_one("img")
        seller = card.get("data-product-seller")
        if seller and seller.lower() != "pccomponentes":
            title = f"{title} (vendido por {seller})"
        return Offer(
            source=self.id,
            url=url,
            title=title.strip(),
            price=price,
            category=category,
            condition="new",
            in_stock=in_stock,
            old_price=old,
            image=img.get("src") if img else None,
            query=query,
        )

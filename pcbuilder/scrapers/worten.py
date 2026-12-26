"""Worten (worten.pt).

Data source: the JSON endpoint the site's own Nuxt frontend calls for search
results: POST https://www.worten.pt/worten-api/search-products with body
{"query": ..., "params": {"pageNumber": 0, "pageSize": 24|48}}.
The response joins search hits with product details, offers (price/stock)
and sellers (Worten itself or marketplace sellers).
"""
from __future__ import annotations

import logging
import random
import time
from typing import Optional

import requests

from ..models import Offer
from .base import Scraper, parse_price, register

log = logging.getLogger("pcbuilder.scrapers")

BASE = "https://www.worten.pt"
API = BASE + "/worten-api/search-products"
MAX_RESULTS = 30


@register
class Worten(Scraper):
    id = "worten"
    name = "Worten"
    condition = "new"

    def _post(self, payload: dict) -> Optional[dict]:
        wait = self.min_delay + random.uniform(0, 0.8) - (time.time() - self._last)
        if wait > 0:
            time.sleep(wait)
        self._last = time.time()
        try:
            r = self.session.post(
                API,
                json=payload,
                timeout=20,
                headers={
                    "Accept": "application/json",
                    "Origin": BASE,
                    "Referer": f"{BASE}/search?query={requests.utils.quote(payload['query'])}",
                },
            )
            if r.status_code != 200:
                log.warning("worten: HTTP %s for search %r", r.status_code, payload["query"])
                return None
            return r.json()
        except (requests.RequestException, ValueError) as e:
            log.warning("worten: %s", e)
            return None

    def search(self, query: str, category: str) -> list[Offer]:
        try:
            data = self._post({"query": query, "params": {"pageNumber": 0, "pageSize": 48}})
            if not data:
                return []
            return self._parse(data, query, category)
        except Exception as e:  # never raise
            log.warning("worten: parse error for %r: %s", query, e)
            return []

    def _parse(self, data: dict, query: str, category: str) -> list[Offer]:
        det = data.get("detailsResponse") or {}
        products = (det.get("productsData") or {}).get("products") or []
        offers = {o.get("offer_id"): o for o in (det.get("offersData") or {}).get("offers") or []}
        urls = {w.get("id"): w.get("url") for w in (det.get("productsCanonicalsData") or {}).get("web_items") or []}
        sellers = {s.get("seller_id"): s.get("name") for s in det.get("sellersData") or []}

        # keep search ranking order from searchResponse.hits when available
        order = [((h.get("product") or {}).get("id")) for h in (data.get("searchResponse") or {}).get("hits") or []]
        rank = {wid: i for i, wid in enumerate(order)}
        products = sorted(
            products,
            key=lambda p: rank.get(((p.get("meta") or {}).get("refs") or {}).get("webitem_id"), 10_000),
        )

        out: list[Offer] = []
        seen: set[str] = set()
        for p in products:
            refs = (p.get("meta") or {}).get("refs") or {}
            title = ((p.get("properties") or {}).get("text") or {}).get("name")
            path = urls.get(refs.get("webitem_id"))
            offer_id = (p.get("woffer") or {}).get("offer_id")
            off = offers.get(offer_id) or {}
            price_d = off.get("price") or {}
            price = parse_price(price_d.get("final"))
            if not title or not path or not price:
                continue
            url = BASE + path if path.startswith("/") else path
            if url in seen:
                continue
            seen.add(url)
            old = parse_price(price_d.get("original"))
            old_price = old if old and old > price + 0.01 else None
            stock = (off.get("stock") or {}).get("is_in_stock")
            seller = sellers.get(off.get("seller_id"))
            if seller and seller.strip().lower() != "worten":
                title = f"{title} [{seller}]"
            img = p.get("image") or {}
            img_hash = (img.get("transforms") or {}).get("default") or img.get("url")
            image = f"{BASE}/i/{img_hash}" if img_hash else None
            out.append(Offer(
                source=self.id,
                url=url,
                title=title,
                price=price,
                category=category,
                condition="new",
                in_stock=stock if isinstance(stock, bool) else None,
                old_price=old_price,
                image=image,
                query=query,
            ))
            if len(out) >= MAX_RESULTS:
                break
        return out

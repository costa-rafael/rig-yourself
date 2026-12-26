"""PCDiga (https://www.pcdiga.com).

The site's HTML search page is rendered client-side (Next.js). Its frontend
queries a Typesense cluster with a public, search-only key embedded in the
JS bundle. We call the same endpoint/preset the site uses for /search.

If the key or collection rotates, re-discover it by grepping the
/_next/static/chunks/*.js files for "typesense.net" and "X-TYPESENSE-API-KEY".
"""
from __future__ import annotations

import logging
import random
import time
from typing import Optional

import requests

from ..models import Offer
from .base import Scraper, register

log = logging.getLogger("pcbuilder.scrapers")

TS_HOST = "https://mf4snwi6k072xjq3p.a1.typesense.net"
TS_KEY = "DwrICRHHw61FDorv2IzVFPs5lhtP2jEH"   # public search-only key from the site bundle
TS_COLLECTION = "pcdiga-typesense-prod"
TS_PRESET = "production_pcdiga.com_search"
BASE = "https://www.pcdiga.com"


@register
class PCDiga(Scraper):
    id = "pcdiga"
    name = "PCDiga"

    def _post(self, url: str, payload: dict) -> Optional[requests.Response]:
        # same politeness as Scraper.get, but POST (Typesense multi_search)
        wait = self.min_delay + random.uniform(0, 0.8) - (time.time() - self._last)
        if wait > 0:
            time.sleep(wait)
        self._last = time.time()
        try:
            r = self.session.post(url, json=payload, timeout=20, headers={
                "X-TYPESENSE-API-KEY": TS_KEY,
                "Origin": BASE,
                "Referer": BASE + "/",
                "Accept": "application/json",
            })
            if r.status_code != 200:
                log.warning("%s: HTTP %s for %s", self.id, r.status_code, url)
                return None
            return r
        except requests.RequestException as e:
            log.warning("%s: %s for %s", self.id, e, url)
            return None

    def search(self, query: str, category: str) -> list[Offer]:
        try:
            payload = {"searches": [{
                "q": query,
                "collection": TS_COLLECTION,
                "preset": TS_PRESET,
                "per_page": 30,
                "page": 1,
            }]}
            r = self._post(f"{TS_HOST}/multi_search", payload)
            if r is None:
                return []
            res = (r.json().get("results") or [{}])[0]
            if "error" in res:
                log.warning("%s: typesense error %s", self.id, res.get("error"))
                return []
            offers: list[Offer] = []
            for hit in res.get("hits", []):
                o = self._to_offer(hit.get("document") or {}, query, category)
                if o:
                    offers.append(o)
            return offers
        except Exception as e:  # never raise
            log.warning("%s: search failed for %r: %s", self.id, query, e)
            return []

    def _to_offer(self, d: dict, query: str, category: str) -> Optional[Offer]:
        url_key = d.get("MagentoUrlKey")
        title = d.get("title") or d.get("title_v1")
        price = d.get("sale_price") or d.get("price")
        if not (url_key and title and price):
            return None
        price = round(float(price), 2)
        regular = d.get("price")
        old = round(float(regular), 2) if regular and float(regular) > price else None
        stock = d.get("stock_bool")
        if stock is None and d.get("stock_status"):
            stock = d["stock_status"].lower() == "em stock"
        return Offer(
            source=self.id,
            url=f"{BASE}/{url_key.lstrip('/')}",
            title=str(title).strip(),
            price=price,
            category=category,
            condition="new",
            in_stock=bool(stock) if stock is not None else None,
            old_price=old,
            image=d.get("image"),
            query=query,
        )

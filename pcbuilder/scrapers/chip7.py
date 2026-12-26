"""Chip7 (chip7.pt).

Data source: the Typesense instant-search proxy the site's own search box
uses: POST https://chip7.pt/api/instant-search/multi_search with header
X-TYPESENSE-API-KEY = the public, search-only scoped key embedded in every
page (window config JSON, "typesense":{"key": ...}). The key is read from the
home page once per scraper instance; a last-known key is used as fallback.

Note: plain `curl` gets a Cloudflare challenge on chip7.pt, but the python
requests client used by the app is served normally. If Cloudflare starts
challenging it too, search() just returns [] (we never try to solve it).
"""
from __future__ import annotations

import json
import logging
import random
import re
import time
from typing import Optional

import requests

from ..models import Offer
from .base import Scraper, parse_price, register

log = logging.getLogger("pcbuilder.scrapers")

BASE = "https://chip7.pt"
API = BASE + "/api/instant-search/multi_search"
FALLBACK_KEY = (
    "RzRXbm13UWxYbmJtRGR2MVB3cnhVb3M4WmdCZVYyck5uZm9JdUo0RnpIND1Ebjd2eyJzZWFyY2hfY3V0b2ZmX21z"
    "IjoyMDAwLCJtYXhfY2FuZGlkYXRlcyI6MTAwfQ=="
)
MAX_RESULTS = 30


@register
class Chip7(Scraper):
    id = "chip7"
    name = "Chip7"
    condition = "new"

    def __init__(self) -> None:
        super().__init__()
        self._key: Optional[str] = None
        self._collection = "products"
        self._preset = "default"

    def _load_config(self) -> None:
        if self._key:
            return
        r = self.get(BASE + "/")
        if r is not None and "Just a moment" not in r.text[:3000]:
            # config is a JSON.parse('...') string with "-escaped quotes
            t = r.text.replace("\\u0022", '"').replace("\\/", "/")
            m = re.search(r'"typesense":\{"host":.*?"key":"([A-Za-z0-9+/=]+)"', t)
            if m:
                self._key = m.group(1)
            m = re.search(r'"preset":"([^"]+)"', t)
            if m:
                self._preset = m.group(1)
            m = re.search(r'"index":"([^"]+)"', t)
            if m:
                self._collection = m.group(1)
        if not self._key:
            log.info("chip7: search key not found on home page, using fallback")
            self._key = FALLBACK_KEY

    def _post(self, body: dict) -> Optional[dict]:
        wait = self.min_delay + random.uniform(0, 0.8) - (time.time() - self._last)
        if wait > 0:
            time.sleep(wait)
        self._last = time.time()
        try:
            r = self.session.post(
                API, json=body, timeout=20,
                headers={"X-TYPESENSE-API-KEY": self._key, "Accept": "application/json",
                         "Origin": BASE, "Referer": BASE + "/"},
            )
            if r.status_code != 200:
                log.warning("chip7: HTTP %s from search API", r.status_code)
                return None
            return r.json()
        except (requests.RequestException, ValueError) as e:
            log.warning("chip7: %s", e)
            return None

    def search(self, query: str, category: str) -> list[Offer]:
        try:
            self._load_config()
            data = self._post({"searches": [{
                "collection": self._collection, "q": query,
                "per_page": MAX_RESULTS, "preset": self._preset,
            }]})
            if not data:
                return []
            res = (data.get("results") or [{}])[0]
            if res.get("error"):
                log.warning("chip7: search error %s", res.get("error"))
                if self._key != FALLBACK_KEY:
                    self._key = None  # maybe rotated; reload next time
                return []
            return self._parse(res.get("hits") or [], query, category)
        except Exception as e:  # never raise
            log.warning("chip7: error for %r: %s", query, e)
            return []

    def _parse(self, hits: list, query: str, category: str) -> list[Offer]:
        out: list[Offer] = []
        for h in hits:
            d = h.get("document") or {}
            url, title = d.get("url"), d.get("name")
            price = d.get("price_raw")
            price = float(price) if isinstance(price, (int, float)) else parse_price(d.get("price"))
            if not url or not title or not price:
                continue
            old = parse_price(d.get("price_original"))
            old_price = old if old and old > price + 0.01 else None
            status = d.get("availability_status")
            if status == 1:
                in_stock: Optional[bool] = True
            elif status == 99:
                in_stock = False
            else:
                txt = re.sub(r"<[^>]+>|\s+", " ", d.get("availability_status_html") or "").strip().lower()
                in_stock = True if txt.startswith("dispon") else (False if "indispon" in txt or "esgot" in txt else None)
            out.append(Offer(
                source=self.id, url=url if url.startswith("http") else BASE + url,
                title=title.strip(), price=round(price, 2), category=category,
                condition="new", in_stock=in_stock, old_price=old_price,
                image=d.get("media") or None, query=query,
            ))
        return out[:MAX_RESULTS]

"""CustoJusto (second-hand marketplace, Next.js site).

The search page embeds results in <script id="__NEXT_DATA__"> at
props.pageProps.listItems (already sorted newest first:
SORT_DESC_PUBLISH_DATE, 40 per page, all query words must match).

Category used: "Informática e Acessórios" (id 3020), URL path
/portugal/informatica/informatica-acessorios/q/<query>. CustoJusto has no
finer "components" category, so full PCs/laptops also show up; the
collector's min/max price filter handles most of them. If the category
returns nothing we retry once across all categories.

Only listing data is kept: title, price, url, image, district/county.
No seller names, phones or user ids.
"""
from __future__ import annotations

import json
import logging
import re
from urllib.parse import quote

from ..models import Offer
from .base import Scraper, register

log = logging.getLogger("pcbuilder.scrapers")

BASE = "https://www.custojusto.pt"
NEXT_RE = re.compile(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', re.S)


@register
class CustoJusto(Scraper):
    id = "custojusto"
    name = "CustoJusto"
    condition = "used"
    min_delay = 2.0

    def _url(self, query: str, with_category: bool) -> str:
        q = quote(query.strip().lower())
        path = "portugal/informatica/informatica-acessorios" if with_category else "portugal"
        return f"{BASE}/{path}/q/{q}"

    def _fetch_items(self, url: str) -> list[dict] | None:
        r = self.get(url)
        if r is None:
            return None
        m = NEXT_RE.search(r.text)
        if not m:
            log.warning("custojusto: no __NEXT_DATA__ (blocked or layout changed) for %s", url)
            return None
        data = json.loads(m.group(1))
        return (data.get("props") or {}).get("pageProps", {}).get("listItems") or []

    def search(self, query: str, category: str) -> list[Offer]:
        try:
            items = self._fetch_items(self._url(query, True))
            if items is not None and not items:
                items = self._fetch_items(self._url(query, False))
            return [o for o in (self._to_offer(i, query, category) for i in items or []) if o][:40]
        except Exception as e:  # never raise
            log.warning("custojusto: search %r failed: %s", query, e)
            return []

    def _to_offer(self, it: dict, query: str, category: str) -> Offer | None:
        if it.get("type", "sell") != "sell":  # "buy" = "compro" ads
            return None
        price = it.get("price")
        if not isinstance(price, (int, float)) or price <= 0:
            return None
        title = (it.get("title") or "").strip()
        path = (it.get("url") or "").split("?")[0]
        if not title or not path:
            return None
        url = path if path.startswith("http") else BASE + path
        loc = it.get("locationNames") or {}
        county, district = (loc.get("county") or "").strip(), (loc.get("district") or "").strip()
        location = ", ".join(dict.fromkeys(x for x in (county, district) if x)) or None
        old = it.get("oldPrice")
        specs: dict = {}
        if it.get("companyAd"):
            specs["seller_type"] = "business"
        return Offer(
            source=self.id, url=url, title=title, price=round(float(price), 2),
            category=category, condition="used",
            old_price=float(old) if isinstance(old, (int, float)) and old > price else None,
            image=it.get("imageFullURL") or None, location=location,
            query=query, specs=specs,
        )

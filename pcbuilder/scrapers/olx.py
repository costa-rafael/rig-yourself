"""OLX Portugal (second-hand marketplace).

OLX's JSON API (/api/v1/offers/) is behind a CloudFront WAF that answers
403 to non-browser clients, so we do NOT use it. Instead we read the public
search results page, which embeds the same listing data as
`window.__PRERENDERED_STATE__` (a JSON string literal).

Results are filtered to titles containing the query's model tokens
(see matches()) and sorted newest first.

Category used: 5371 "Componentes e Peças"
(tecnologia-e-informatica/computadores-informatica/componentes-e-pecas),
which excludes laptops (4753) and full PCs (4731). If a query returns nothing
in that category we retry once without a category.

Only listing data is kept: title, price, url, first photo, city/region.
No seller names, phones or other personal data.
"""
from __future__ import annotations

import json
import logging
import re
from urllib.parse import quote

from ..models import Offer
from .base import Scraper, register

log = logging.getLogger("pcbuilder.scrapers")

BASE = "https://www.olx.pt"
COMPONENTS_PATH = "tecnologia-e-informatica/computadores-informatica/componentes-e-pecas"
STATE_RE = re.compile(r'window\.__PRERENDERED_STATE__\s*=\s*("(?:[^"\\]|\\.)*")', re.S)


def _compact(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def _key_tokens(query: str) -> list[str]:
    """Tokens that must appear in the title: those containing a digit
    (model numbers like 4080, 9800x3d, ddr5, 32gb), except CAS latency
    (cl30), which sellers rarely write."""
    return [_compact(t) for t in query.split()
            if re.search(r"\d", t) and not re.fullmatch(r"cl\d+", t.lower())]


def matches(query: str, title: str) -> bool:
    ct = _compact(title)
    return all(t in ct for t in _key_tokens(query))


def _slug(query: str) -> str:
    s = re.sub(r"\s+", "-", query.strip().lower())
    return quote(s, safe="-")


@register
class OLX(Scraper):
    id = "olx"
    name = "OLX"
    condition = "used"
    min_delay = 2.0

    def _url(self, query: str, with_category: bool) -> str:
        path = COMPONENTS_PATH if with_category else "ads"
        # Default (relevance) order: OLX search is fuzzy, so date order would
        # bury real matches under unrelated recent listings. We filter by
        # key tokens and then sort newest first ourselves.
        return f"{BASE}/{path}/q-{_slug(query)}/"

    def _fetch_ads(self, url: str) -> list[dict] | None:
        r = self.get(url)
        if r is None:
            return None
        m = STATE_RE.search(r.text)
        if not m:
            log.warning("olx: no __PRERENDERED_STATE__ (blocked or layout changed) for %s", url)
            return None
        state = json.loads(json.loads(m.group(1)))
        return (state.get("listing") or {}).get("listing", {}).get("ads") or []

    def search(self, query: str, category: str) -> list[Offer]:
        try:
            ads = self._fetch_ads(self._url(query, True))
            if ads is not None and not ads:
                ads = self._fetch_ads(self._url(query, False))
            ads = [a for a in ads or [] if matches(query, a.get("title") or "")]
            ads.sort(key=lambda a: a.get("createdTime") or "", reverse=True)
            return [o for o in (self._to_offer(a, query, category) for a in ads) if o][:40]
        except Exception as e:  # never raise
            log.warning("olx: search %r failed: %s", query, e)
            return []

    def _to_offer(self, a: dict, query: str, category: str) -> Offer | None:
        if a.get("isJob") or a.get("status", "active") != "active":
            return None
        price = a.get("price") or {}
        if price.get("free") or price.get("exchange"):
            return None
        value = (price.get("regularPrice") or {}).get("value")
        if not isinstance(value, (int, float)) or value <= 0:
            return None
        url = (a.get("url") or "").split("?")[0]
        title = (a.get("title") or "").strip()
        if not url or not title:
            return None
        loc = a.get("location") or {}
        city = (loc.get("cityName") or "").strip()
        region = (loc.get("regionName") or loc.get("districtName") or "").strip()
        location = ", ".join(x for x in (city, region) if x) or None
        photos = a.get("photos") or []
        image = photos[0] if photos else None
        if image and ";s=" in image:  # request a reasonable thumbnail size
            image = image.split(";s=")[0] + ";s=400x300"
        specs: dict = {}
        state = next((p.get("normalizedValue") for p in a.get("params") or [] if p.get("key") == "state"), None)
        if state == "new" or (a.get("itemCondition") or "").lower() == "novo":
            specs["listing_state"] = "novo"
        if a.get("isBusiness"):
            specs["seller_type"] = "business"
        if (a.get("category") or {}).get("id") not in (None, 5371):
            specs["olx_category_id"] = a["category"]["id"]
        return Offer(
            source=self.id, url=url, title=title, price=round(float(value), 2),
            category=category, condition="used", image=image, location=location,
            query=query, specs=specs,
        )

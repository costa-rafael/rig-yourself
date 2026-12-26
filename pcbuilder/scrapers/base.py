"""Scraper base class, registry and polite HTTP helper.

Each site lives in its own module in this package, subclasses Scraper,
and is decorated with @register. A scraper must never raise for normal
failures (blocked, layout changed, no results): log and return [].
"""
from __future__ import annotations

import logging
import random
import re
import time
from typing import Optional

import requests

from ..models import Offer

log = logging.getLogger("pcbuilder.scrapers")

REGISTRY: dict[str, type["Scraper"]] = {}

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)


def register(cls: type["Scraper"]) -> type["Scraper"]:
    REGISTRY[cls.id] = cls
    return cls


def parse_price(text: str | None) -> Optional[float]:
    """'1.299,90 €' / '1299.90' / '€ 89' -> float. Returns None if no number."""
    if not text:
        return None
    t = re.sub(r"[^\d,.\-]", "", str(text))
    if not t:
        return None
    if "," in t and "." in t:
        # whichever comes last is the decimal separator
        if t.rfind(",") > t.rfind("."):
            t = t.replace(".", "").replace(",", ".")
        else:
            t = t.replace(",", "")
    elif "," in t:
        t = t.replace(",", ".")
    elif t.count(".") > 1:
        t = t.replace(".", "")
    try:
        return round(float(t), 2)
    except ValueError:
        return None


class Scraper:
    id: str = ""            # short id, e.g. "pcdiga"
    name: str = ""          # display name, e.g. "PCDiga"
    condition: str = "new"  # "new" or "used"
    min_delay: float = 1.5  # seconds between requests to the same site

    def __init__(self) -> None:
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": USER_AGENT,
            "Accept-Language": "pt-PT,pt;q=0.9,en;q=0.8",
            "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
        })
        self._last = 0.0

    def get(self, url: str, **kw) -> Optional[requests.Response]:
        wait = self.min_delay + random.uniform(0, 0.8) - (time.time() - self._last)
        if wait > 0:
            time.sleep(wait)
        self._last = time.time()
        try:
            r = self.session.get(url, timeout=kw.pop("timeout", 20), **kw)
            if r.status_code != 200:
                log.warning("%s: HTTP %s for %s", self.id, r.status_code, url)
                return None
            return r
        except requests.RequestException as e:
            log.warning("%s: %s for %s", self.id, e, url)
            return None

    def search(self, query: str, category: str) -> list[Offer]:
        """Return offers for a free-text query. Must not raise."""
        raise NotImplementedError

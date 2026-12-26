"""Daily collection run + deal detection.

    python -m pcbuilder.collector            # run all searches on all sources, then notify
    python -m pcbuilder.collector --no-notify
    python -m pcbuilder.collector --only pcdiga,olx
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import re
import statistics
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path

from . import compat, db
from .models import Offer
from .scrapers import REGISTRY

log = logging.getLogger("pcbuilder.collector")
ROOT = Path(__file__).resolve().parent.parent
SEARCHES = Path(os.environ.get("PCB_SEARCHES") or ROOT / "searches.json")

# Used-market listings that aren't actually something for sale.
JUNK = re.compile(
    r"\b(compro|procuro|troco|troca|avariad[ao]|para pe[çc]as|n[ãa]o funciona|caixas? vazias?|s[óo] (a )?caixa"
    r"|port[aá]til|laptop|notebook|lote|so-?dimm|rdimm|servidor|upgrade de pc|computador|desktop|pc gam(ing|er) completo)\b",
    re.I)
# Full PCs: the title starts with "PC"/"Computador"/"Torre" — not a single component.
FULL_PC = re.compile(r"^\s*(pc|torre|computador|desktop)\b", re.I)


NOT_COMPONENT = re.compile(r"^\s*(pc|torre|computador|desktop|port[aá]til)\b|\b(port[aá]til|laptop|notebook)\b", re.I)


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def relevant(title: str, s: dict) -> bool:
    """Every query token containing a digit (5080, 9800x3d, 32gb...) must be in the title,
    plus the search's 'must' words; none of its 'exclude' words may be."""
    t = _norm(title)
    for tok in s["query"].split():
        if re.search(r"\d", tok) and not re.match(r"(?i)cl\d+$", tok) and _norm(re.sub(r"(?i)mm$", "", tok)) not in t:
            return False
    if any(_norm(w) not in t for w in s.get("must", [])):
        return False
    if any(re.search(rf"\b{re.escape(w)}\b", title, re.I) for w in s.get("exclude", [])):
        return False
    return not NOT_COMPONENT.search(title)


def load_config() -> dict:
    return json.loads(SEARCHES.read_text())


def _run_source(sid: str, searches: list[dict]) -> tuple[list[Offer], list[str]]:
    scraper = REGISTRY[sid]()
    out, errs = [], []
    for s in searches:
        try:
            for o in scraper.search(s["query"], s["category"]):
                if not (s.get("min_price", 0) <= o.price <= s.get("max_price", 1e9)):
                    continue
                if not relevant(o.title, s):
                    continue
                if o.condition == "used" and (JUNK.search(o.title) or FULL_PC.search(o.title)):
                    continue
                o.category = s["category"]
                o.query = s["query"]
                o.specs = {**compat.extract_specs(o.category, o.title), **(o.specs or {})}
                out.append(o)
        except Exception as e:  # scrapers shouldn't raise, but be safe
            errs.append(f"{sid}/{s['query']}: {e}")
            log.exception("scraper %s failed", sid)
    log.info("%s: %d offers", sid, len(out))
    return out, errs


def collect(only: list[str] | None = None, queries: list[str] | None = None) -> dict:
    cfg = load_config()
    if queries:
        cfg["searches"] = [s for s in cfg["searches"] if s["query"] in queries]
    con = db.connect()
    started = datetime.now().isoformat(timespec="seconds")
    run_id = con.execute("INSERT INTO runs (started) VALUES (?)", (started,)).lastrowid
    con.commit()
    off = set(cfg.get("disabled_sources", []))
    sources = [s for s in REGISTRY if ((s in only) if only else (s not in off))]
    offers, errors = [], []
    # one thread per site: sites run in parallel, requests within a site stay sequential/polite
    with ThreadPoolExecutor(max_workers=max(1, len(sources))) as ex:
        for got, errs in ex.map(lambda sid: _run_source(sid, cfg["searches"]), sources):
            offers += got
            errors += errs
    for o in offers:
        db.upsert_offer(con, o)
    con.execute("UPDATE runs SET finished=?, n_offers=?, errors=? WHERE id=?",
                (datetime.now().isoformat(timespec="seconds"), len(offers),
                 json.dumps(errors, ensure_ascii=False), run_id))
    con.commit()
    return {"run_id": run_id, "offers": len(offers), "sources": sources, "errors": errors}


def find_deals(con=None, category: str | None = None, fresh_days: int = 2) -> list[dict]:
    """Score offers seen recently. Returns list sorted by score desc, each with 'reasons'."""
    con = con or db.connect()
    th = load_config()["deals"]
    since = (datetime.now() - timedelta(days=fresh_days)).isoformat()
    q = "SELECT * FROM offers WHERE last_seen >= ?"
    args: list = [since]
    if category:
        q += " AND category = ?"
        args.append(category)
    rows = [db.row_to_dict(r) for r in con.execute(q, args)]

    # market reference per model = median of NEW offers seen recently
    by_model: dict[str, list[float]] = {}
    for r in rows:
        m = r["specs"].get("model")
        if m and r["condition"] == "new":
            by_model.setdefault(m, []).append(r["price"])
    medians = {m: statistics.median(p) for m, p in by_model.items() if len(p) >= 2}

    today = date.today().isoformat()
    cutoff = (date.today() - timedelta(days=30)).isoformat()
    deals = []
    for r in rows:
        reasons, score = [], 0.0
        hist = con.execute(
            "SELECT MIN(price) FROM price_history WHERE offer_id=? AND day<? AND day>=?",
            (r["id"], today, cutoff)).fetchone()[0]
        if hist and r["price"] < hist * (1 - th["price_drop_pct"] / 100):
            pct = 100 * (1 - r["price"] / hist)
            reasons.append(f"Desceu {pct:.0f}% (mín. 30 dias era {hist:.2f}€)")
            score += pct * 1.5
        if r["old_price"] and r["price"] < r["old_price"] * (1 - th["shop_discount_pct"] / 100):
            pct = 100 * (1 - r["price"] / r["old_price"])
            reasons.append(f"Promoção da loja: -{pct:.0f}% (antes {r['old_price']:.2f}€)")
            score += pct * 0.6  # shop "was" prices are often inflated
        med = medians.get(r["specs"].get("model"))
        if med:
            limit = th["used_below_new_pct"] if r["condition"] == "used" else th["below_market_pct"]
            pct = 100 * (1 - r["price"] / med)
            if pct >= limit:
                if r["condition"] == "used" and pct > 65:
                    reasons.append(f"Suspeito: {pct:.0f}% abaixo do novo — confirmar antes de pagar")
                else:
                    who = "do preço novo" if r["condition"] == "used" else "da mediana das lojas"
                    reasons.append(f"{pct:.0f}% abaixo {who} ({med:.2f}€)")
                    score += pct
        if r["first_seen"][:10] == today and r["condition"] == "used" and reasons:
            reasons.append("Anúncio novo hoje")
            score += 5
        if reasons:
            deals.append({**r, "reasons": reasons, "score": round(score, 1), "market_median": med})
    deals.sort(key=lambda d: d["score"], reverse=True)
    return deals


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="comma-separated scraper ids")
    ap.add_argument("--no-notify", action="store_true")
    ap.add_argument("--queries", help="comma-separated queries from searches.json (default: all)")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    res = collect(a.only.split(",") if a.only else None, a.queries.split(",") if a.queries else None)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    if not a.no_notify:
        from . import notify
        notify.send_daily(find_deals())


if __name__ == "__main__":
    main()

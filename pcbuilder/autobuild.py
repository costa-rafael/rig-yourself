"""Automatic build: pick the best gaming build for a budget from current offers.

Strategy
  1. Candidates = offers seen in the last few days (in stock or unknown), cheapest per model.
     Used offers only if asked, and never ones that look suspicious.
  2. Locked build items are kept; their categories are fixed and their specs constrain the rest.
  3. For every (GPU, CPU) pair, fill the other slots with the cheapest *sensible* compatible part
     (budget-dependent minimums: RAM capacity/speed, SSD size, PSU wattage, case floor price).
  4. Score = gaming performance (GPU-weighted). Best score within budget wins; ties → cheaper.
  5. The winner is validated with compat.check_build — combos with errors are skipped.
"""
from __future__ import annotations

import statistics
from datetime import datetime, timedelta

from . import compat, db
from .models import CATEGORIES

# Relative gaming performance (1440p/4K raster, rough). Unknown → tier-based fallback.
GPU_PERF = {
    "rtx 5090": 100, "rtx 4090": 88, "rtx 5080": 72, "rx 7900 xtx": 66, "rtx 4080 super": 66,
    "rtx 4080": 64, "rtx 5070 ti": 63, "rx 9070 xt": 62, "rtx 4070 ti super": 58, "rx 7900 xt": 57,
    "rx 9070": 56, "rtx 5070": 52, "rtx 4070 ti": 52, "rtx 4070 super": 50, "rtx 3090 ti": 50,
    "rtx 3090": 47, "rx 7900 gre": 48, "rx 7800 xt": 45, "rtx 4070": 44, "rtx 3080 ti": 46,
    "rtx 3080": 42, "rx 6800 xt": 40, "rtx 5060 ti 16gb": 40, "rtx 5060 ti 8gb": 37, "rx 9060 xt 16gb": 38, "rx 9060 xt 8gb": 34, "rx 9070 gre": 52,
    "rx 7700 xt": 38, "rtx 4060 ti": 34, "rtx 3070": 33, "rtx 5060": 32, "rx 7600": 26, "rtx 4060": 27,
}
CPU_PERF = {
    "ryzen 7 9850x3d": 102, "ryzen 7 9800x3d": 100, "ryzen 9 9950x3d": 100, "ryzen 9 9900x3d": 93,
    "ryzen 7 7800x3d": 88, "ryzen 9 7950x3d": 88, "ryzen 9 7900x3d": 82, "core i9-14900k": 85,
    "core i7-14700k": 82, "core ultra 9 285k": 80, "ryzen 9 9950x": 80, "ryzen 9 9900x": 79,
    "ryzen 7 9700x": 78, "core ultra 7 265k": 76, "core i5-14600k": 75, "ryzen 5 9600x": 74,
    "ryzen 7 7700x": 74, "ryzen 7 7700": 72, "core ultra 5 245k": 70, "ryzen 5 7600x": 70,
    "ryzen 5 7600": 68, "ryzen 7 5800x3d": 70, "ryzen 7 5700x3d": 66, "core i5-13400f": 58,
}
GPU_W, CPU_W = 0.78, 0.22

import re as _re
# Titles that are never a sensible pick for a desktop gaming build.
BAD = {
    "ram": _re.compile(r"so-?dimm|portátil|laptop|notebook|rdimm|ecc", _re.I),
    "storage": _re.compile(r"extern|portátil|usb|pro-blade|\bhdd\b|disco rígido(?!.*nvme)|sata", _re.I),
    # PSU brands with poor track records — avoided automatically (you can still add them by hand)
    "psu": _re.compile(r"\b(ntech|mars ?gaming|aerocool|l-link|unykach|nox urano|approx|coolbox)\b", _re.I),
}
# Max price per support part when upgrading with leftover money (beyond this it's mostly looks).
UPGRADE_CAP = {"motherboard": 350, "psu": 220, "cooler": 160, "case": 200, "storage": 450, "ram": 10_000}


def _perf(cat: str, specs: dict) -> float:
    m = specs.get("model", "")
    table, dbt = (GPU_PERF, compat._db_gpu) if cat == "gpu" else (CPU_PERF, compat._db_cpu)
    if m in table:
        return table[m]
    for k, v in table.items():            # "core i7-14700kf" → "core i7-14700k"
        if m.startswith(k):
            return v
    d = dbt(m) or {}
    return (d.get("tier") or 2) * 14


def _num(v):
    return compat._num(v)


def _candidates(con, used: bool, days: int = 4) -> dict[str, list[dict]]:
    since = (datetime.now() - timedelta(days=days)).isoformat()
    rows = [db.row_to_dict(r) for r in con.execute(
        "SELECT * FROM offers WHERE last_seen >= ? AND (in_stock IS NULL OR in_stock = 1)", (since,))]
    new_med: dict[str, list[float]] = {}
    for r in rows:
        if r["condition"] == "new" and r["specs"].get("model"):
            new_med.setdefault(r["specs"]["model"], []).append(r["price"])
    med = {k: statistics.median(v) for k, v in new_med.items()}
    best: dict[tuple, dict] = {}
    for r in rows:
        m = r["specs"].get("model")
        if not m:
            continue
        if r["condition"] == "used":
            if not used or (m in med and r["price"] < 0.35 * med[m]):
                continue
        if BAD.get(r["category"]) and BAD[r["category"]].search(r["title"]):
            continue
        r["specs"] = {**compat.extract_specs(r["category"], r["title"]), **r["specs"]}
        key = (r["category"], m)
        if key not in best or r["price"] < best[key]["price"]:
            best[key] = r
    out: dict[str, list[dict]] = {c: [] for c in CATEGORIES}
    for (cat, _), r in best.items():
        out[cat].append(r)
    for c in out:
        out[c].sort(key=lambda r: r["price"])
    return out


def _mins(budget: float) -> dict:
    """Sensible minimums so the cheapest-compatible pick isn't junk."""
    return {
        "ram_gb": 32 if budget >= 1300 else 16,
        "ram_speed": 6000 if budget >= 1800 else 5200,
        "ssd_gb": 2000 if budget >= 1800 else 1000,
        "case_min": 60 if budget < 2000 else 80,
        "psu_eff": {"Gold", "Platinum", "Titanium"} if budget >= 1500 else None,
        "ram_modules": 2,
    }


def _item(r: dict) -> dict:
    return {"category": r["category"], "title": r["title"], "specs": r["specs"], "qty": 1,
            "price": r["price"], "offer": r}


def _pick(cands, ok):
    for r in cands:          # sorted by price → first match is the cheapest
        if ok(r["specs"]):
            return r
    return None


def _fill(cpu, gpu, cands, locked: dict, mins: dict):
    """Cheapest sensible compatible parts for the other slots. None if impossible."""
    cs, gs = cpu["specs"], gpu["specs"]
    chosen = {"cpu": cpu, "gpu": gpu}
    sock, mem = cs.get("socket"), compat._norm_mem(cs.get("memory_type")) if cs.get("memory_type") else None

    def take(cat, ok):
        if cat in locked:
            chosen[cat] = locked[cat]
            return ok(locked[cat]["specs"]) or True   # locked parts are user decisions; check_build will flag
        r = _pick(cands[cat], ok)
        if r:
            chosen[cat] = r
        return bool(r)

    if not take("motherboard", lambda s: s.get("socket") == sock and (
            not mem or not s.get("memory_type") or mem == "DDR4/DDR5" or s["memory_type"] == mem)):
        return None
    mb = chosen["motherboard"]["specs"]
    mb_mem = mb.get("memory_type") or (mem if mem in ("DDR4", "DDR5") else "DDR5")
    mb_ff = mb.get("form_factor", "ATX")

    if not take("ram", lambda s: s.get("memory_type") == mb_mem and (_num(s.get("capacity_gb")) or 0) >= mins["ram_gb"]
                and (mb_mem == "DDR4" or (_num(s.get("speed_mts")) or 0) >= mins["ram_speed"])
                and mins["ram_modules"] <= (_num(s.get("modules")) or 2) <= 2):
        return None
    if "storage" in locked:
        chosen["storage"] = locked["storage"]
    else:
        ok_ssd = [r for r in cands["storage"] if r["specs"].get("interface", "nvme") == "nvme"
                  and mins["ssd_gb"] <= (_num(r["specs"].get("capacity_gb")) or 0) <= 2 * mins["ssd_gb"]]
        if not ok_ssd:
            return None
        # euro per GB, but cap at 1.4x the cheapest sufficient drive so it stays sensible
        cheap = min(r["price"] for r in ok_ssd)
        chosen["storage"] = min((r for r in ok_ssd if r["price"] <= 1.4 * cheap),
                                key=lambda r: r["price"] / _num(r["specs"]["capacity_gb"]))

    est = compat.check_build([_item(cpu), _item(gpu)])["summary"].get("recommended_psu_w") or 750
    if not take("psu", lambda s: (_num(s.get("wattage")) or 0) >= est and (
            not mins["psu_eff"] or s.get("efficiency") in mins["psu_eff"])):
        return None

    glen = _num(gs.get("length_mm"))
    if not take("case", lambda s: mb_ff in (s.get("form_factors_supported") or [])
                and (not glen or not s.get("max_gpu_length_mm") or _num(s["max_gpu_length_mm"]) >= glen)):
        return None
    # floor price for cases (cheap junk cases): enforce after match if a pricier compatible one exists
    if "case" not in locked and chosen["case"]["price"] < mins["case_min"]:
        better = _pick([r for r in cands["case"] if r["price"] >= mins["case_min"]],
                       lambda s: mb_ff in (s.get("form_factors_supported") or []))
        if better:
            chosen["case"] = better

    power = _num(cs.get("tdp_w")) or 120
    needs_cooler = not compat._bool(cs.get("cooler_included")) or power > 105
    if needs_cooler or "cooler" in locked:
        case_s = chosen["case"]["specs"]
        maxh, maxr = _num(case_s.get("max_cooler_height_mm")), _num(case_s.get("max_radiator_mm"))

        def cool_ok(s):
            if s.get("sockets") and sock and sock not in s["sockets"]:
                return False
            if s.get("type") == "aio":
                r = _num(s.get("radiator_mm")) or 240
                return (not maxr or r <= maxr) and (r >= 280 or power < 150)
            h = _num(s.get("height_mm"))
            return not (maxh and h and h > maxh)
        if not take("cooler", cool_ok):
            return None
    return chosen


RELAXED = {"ram_gb": 16, "ram_speed": 4800, "ssd_gb": 1000, "case_min": 40, "psu_eff": None, "ram_modules": 1}


def _builds(budget, cands, locked, mins):
    """All feasible, error-free builds within budget: [(score, total, parts, check)], one per GPU×CPU."""
    gpus = [locked["gpu"]] if "gpu" in locked else cands["gpu"]
    cpus = [locked["cpu"]] if "cpu" in locked else cands["cpu"]
    out = []
    for g in gpus:
        for c in cpus:
            if g["price"] + c["price"] > budget:
                continue
            gp, cp = _perf("gpu", g["specs"]), _perf("cpu", c["specs"])
            # a CPU far below the GPU wastes money; penalise imbalance
            bal = min(1.0, cp / max(1, gp * 0.9)) if gp > 60 else 1.0
            score = GPU_W * gp + CPU_W * cp * bal
            parts = _fill(c, g, cands, locked, mins)
            if not parts:
                continue
            total = sum(p["price"] or 0 for p in parts.values())
            if total > budget:
                continue
            check = compat.check_build([_item(p) for p in parts.values()])
            if any(i["level"] == "error" for i in check["issues"]):
                continue
            out.append((score, total, parts, check))
    return out


# Value mode: take the most powerful build whose performance-per-euro is still within
# VALUE_KEEP of the best performance-per-euro available. Above that, extra euros buy too little.
VALUE_KEEP = 0.85


def _choose(builds, mode):
    if not builds:
        return None, None
    strongest = max(builds, key=lambda b: (b[0], -b[1]))
    if mode == "max":
        return strongest, None
    best_v = max(b[0] / b[1] for b in builds)
    good = [b for b in builds if b[0] / b[1] >= VALUE_KEEP * best_v]
    pick = max(good, key=lambda b: (b[0], -b[1]))
    return pick, (strongest if strongest[0] > pick[0] + 0.5 else None)


# How the money left over is shared when upgrading the "support" parts (price ≈ quality).
UPGRADE_SHARE = {"motherboard": 0.25, "storage": 0.2, "psu": 0.15, "cooler": 0.15, "case": 0.15, "ram": 0.10}


def _better(cat, a, b) -> bool:
    """For RAM/SSD only accept upgrades that are measurably better; others: price ≈ quality."""
    n = lambda d, k: _num(d.get(k)) or 0
    if cat == "ram":
        if n(b, "modules") != 2 or b.get("memory_type") != a.get("memory_type"):
            return False
        return n(b, "capacity_gb") > n(a, "capacity_gb") or (
            n(b, "capacity_gb") == n(a, "capacity_gb") and n(b, "speed_mts") >= n(a, "speed_mts")
            and 0 < n(b, "cas") < (n(a, "cas") or 99))
    if cat == "storage":
        return b.get("interface", "nvme") == "nvme" and n(b, "capacity_gb") >= n(a, "capacity_gb")
    if cat == "psu":
        return n(b, "wattage") >= n(a, "wattage")
    return True


def _issues(parts):
    chk = compat.check_build([_item(p) for p in parts.values()])
    lv = [i["level"] for i in chk["issues"]]
    return lv.count("error"), lv.count("warning"), chk


def _upgrade(best, budget, cands, locked):
    score, total, parts, check = best
    left = budget - total
    if left < 30:
        return best
    _, base_warn, _ = _issues(parts)
    for cat, share in UPGRADE_SHARE.items():
        if cat in locked or cat not in parts:
            continue
        cur = parts[cat]
        allowance = min(cur["price"] + left * share, max(UPGRADE_CAP[cat], cur["price"]))
        for r in sorted(cands[cat], key=lambda r: -r["price"]):
            if r["price"] <= cur["price"] or r["price"] > allowance or not _better(cat, cur["specs"], r["specs"]):
                continue
            trial = {**parts, cat: r}
            err, warn, _ = _issues(trial)
            if err == 0 and warn <= base_warn:
                left -= r["price"] - cur["price"]
                parts = trial
                break
    total = sum(p["price"] or 0 for p in parts.values())
    return (score, total, parts, _issues(parts)[2])


def autobuild(budget: float, used: bool = False, con=None, mode: str = "value") -> dict:
    con = con or db.connect()
    cands = _candidates(con, used)
    locked_rows = [db.row_to_dict(r) for r in con.execute("SELECT * FROM build_items WHERE locked = 1")]
    locked = {}
    for r in locked_rows:
        r["specs"] = {**compat.extract_specs(r["category"], r["title"]), **r["specs"]}
        locked.setdefault(r["category"], r)
    notes = []
    empty = [c for c in ("cpu", "gpu", "motherboard", "ram", "psu", "case") if not cands[c] and c not in locked]
    if empty:
        return {"ok": False, "items": [], "total": 0, "budget": budget,
                "notes": ["Ainda não há ofertas para: " + ", ".join(CATEGORIES[c] for c in empty)
                          + ". Atualiza os preços primeiro."]}

    best = stronger = None
    for mins in (_mins(budget), RELAXED):
        best, stronger = _choose(_builds(budget, cands, locked, mins), mode)
        if best:
            if mins is RELAXED:
                notes.append("Orçamento apertado: baixei os mínimos (RAM/SSD/fonte) para caber.")
            break

    if not best:
        cheapest = None
        gpus = [locked["gpu"]] if "gpu" in locked else cands["gpu"]
        cpus = [locked["cpu"]] if "cpu" in locked else cands["cpu"]
        for g in gpus[:15]:
            for c in cpus[:15]:
                parts = _fill(c, g, cands, locked, RELAXED)
                if parts:
                    t = sum(p["price"] or 0 for p in parts.values())
                    cheapest = t if cheapest is None else min(cheapest, t)
        msg = "Não encontrei uma montagem compatível dentro de {:.0f} €.".format(budget)
        if cheapest:
            msg += f" A mais barata possível com as ofertas atuais custa ~{cheapest:.0f} €."
        return {"ok": False, "items": [], "total": 0, "budget": budget, "notes": [msg]}

    if mode == "max":
        best = _upgrade(best, budget, cands, locked)
    score, total, parts, check = best
    left = budget - total
    if mode == "value":
        notes.insert(0, f"Escolhido pela relação qualidade/preço: {total:.0f} € (poupas {left:.0f} € do orçamento).")
        if stronger:
            gain = 100 * (stronger[0] / score - 1)
            extra = stronger[1] - total
            g = stronger[2]["gpu"]["specs"].get("model", "").upper()
            c = stronger[2]["cpu"]["specs"].get("model", "").title()
            notes.append(f"A opção mais potente que cabe ({g} + {c}) custaria +{extra:.0f} € "
                         f"para ~{gain:.0f}% mais desempenho — não compensa.")
    elif left > 150:
        why = ("porque a gráfica/processador estão fixados" if {"gpu", "cpu"} & set(locked)
               else "não há gráfica/processador melhor à venda")
        notes.append(f"Sobram {left:.0f} € ({why}). Podes subir RAM, SSD ou caixa à mão.")
    kept = [CATEGORIES[c] for c in locked]
    if kept:
        notes.append("Mantive as peças fixadas: " + ", ".join(kept) + ".")
    if used:
        n_used = sum(1 for p in parts.values() if p.get("condition") == "used")
        if n_used:
            notes.append(f"{n_used} peça(s) usada(s) — confirma estado e garantia antes de comprar.")
    order = list(CATEGORIES)
    items = [{"category": cat, "offer": p, "locked": cat in locked}
             for cat, p in sorted(parts.items(), key=lambda kv: order.index(kv[0]))]
    return {"ok": True, "items": items, "total": round(total, 2), "budget": budget,
            "score": round(score, 1), "notes": notes, "check": check}


def apply(budget: float, used: bool = False, mode: str = "value") -> dict:
    con = db.connect()
    res = autobuild(budget, used, con, mode)
    if not res["ok"]:
        return res
    now = datetime.now().isoformat(timespec="seconds")
    con.execute("DELETE FROM build_items WHERE locked = 0")
    for it in res["items"]:
        if it["locked"]:
            continue
        o = it["offer"]
        con.execute(
            """INSERT INTO build_items (category, offer_id, title, price, url, source, condition, specs, added_at, locked)
               VALUES (?,?,?,?,?,?,?,?,?,0)""",
            (o["category"], o["id"], o["title"], o["price"], o["url"], o["source"], o["condition"],
             db.json.dumps(o["specs"], ensure_ascii=False), now))
    con.commit()
    return res

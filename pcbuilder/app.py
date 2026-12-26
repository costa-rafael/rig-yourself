"""Local web app: python -m pcbuilder.app  ->  http://localhost:8765

API (JSON):
  GET    /api/meta                      categories, spec fields, sources, last run
  GET    /api/offers?category=&condition=new|used&q=&source=&sort=price|recent&limit=
  GET    /api/deals?category=
  GET    /api/offers/<id>/history       [{day, price}]
  GET    /api/build                     {items, check}
  POST   /api/build                     {offer_id} | {category, title, price?, url?, specs?}
  PATCH  /api/build/<id>                {specs?, qty?, price?, title?}
  DELETE /api/build/<id>
  GET    /api/searches   PUT /api/searches   (searches.json content)
  POST   /api/collect                   start a collection run in background
  GET    /api/status                    {running, last_run}
"""
from __future__ import annotations

import json
import logging
import threading
from datetime import datetime, timedelta
from pathlib import Path

from flask import Flask, abort, jsonify, request, send_from_directory

from . import autobuild, collector, compat, db
from .models import CATEGORIES
from .scrapers import REGISTRY

STATIC = Path(__file__).resolve().parent / "static"
app = Flask(__name__, static_folder=None)
_running = threading.Lock()


def _last_run(con):
    r = con.execute("SELECT * FROM runs ORDER BY id DESC LIMIT 1").fetchone()
    if not r:
        return None
    d = dict(r)
    d["errors"] = json.loads(d["errors"] or "[]")
    return d


@app.get("/")
def index():
    return send_from_directory(STATIC, "index.html")


@app.get("/static/<path:p>")
def static_files(p):
    return send_from_directory(STATIC, p)


@app.get("/api/meta")
def meta():
    con = db.connect()
    return jsonify({
        "categories": CATEGORIES,
        "spec_fields": compat.SPEC_FIELDS,
        "sources": [{"id": c.id, "name": c.name, "condition": c.condition} for c in REGISTRY.values()],
        "last_run": _last_run(con),
    })


@app.get("/api/offers")
def offers():
    con = db.connect()
    a = request.args
    days = int(a.get("days", 3))
    q = "SELECT * FROM offers WHERE last_seen >= ?"
    args: list = [(datetime.now() - timedelta(days=days)).isoformat()]
    for key in ("category", "condition", "source"):
        if a.get(key):
            q += f" AND {key} = ?"
            args.append(a[key])
    if a.get("q"):
        for word in a["q"].split():
            q += " AND title LIKE ?"
            args.append(f"%{word}%")
    if a.get("max_price"):
        q += " AND price <= ?"
        args.append(float(a["max_price"]))
    q += " ORDER BY " + ("first_seen DESC" if a.get("sort") == "recent" else "price ASC")
    q += " LIMIT ?"
    args.append(min(int(a.get("limit", 300)), 2000))
    return jsonify([db.row_to_dict(r) for r in con.execute(q, args)])


@app.get("/api/deals")
def deals():
    ds = collector.find_deals(category=request.args.get("category") or None)
    if request.args.get("condition"):
        ds = [d for d in ds if d["condition"] == request.args["condition"]]
    return jsonify(ds)


@app.get("/api/offers/<int:oid>/history")
def history(oid):
    con = db.connect()
    rows = con.execute("SELECT day, price FROM price_history WHERE offer_id=? ORDER BY day", (oid,))
    return jsonify([dict(r) for r in rows])


def _build(con):
    items = [db.row_to_dict(r) for r in con.execute("SELECT * FROM build_items ORDER BY id")]
    return {"items": items, "check": compat.check_build(items)}


@app.get("/api/build")
def build_get():
    return jsonify(_build(db.connect()))


@app.post("/api/build")
def build_add():
    con = db.connect()
    body = request.get_json(force=True)
    now = datetime.now().isoformat(timespec="seconds")
    if body.get("offer_id"):
        o = con.execute("SELECT * FROM offers WHERE id=?", (body["offer_id"],)).fetchone()
        if not o:
            abort(404)
        con.execute(
            """INSERT INTO build_items (category, offer_id, title, price, url, source, condition, specs, added_at)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (o["category"], o["id"], o["title"], o["price"], o["url"], o["source"], o["condition"], o["specs"], now))
    else:
        cat = body.get("category")
        if cat not in CATEGORIES or not body.get("title"):
            abort(400, "category and title required")
        specs = {**compat.extract_specs(cat, body["title"]), **(body.get("specs") or {})}
        con.execute(
            """INSERT INTO build_items (category, title, price, url, source, condition, specs, added_at)
               VALUES (?,?,?,?,?,?,?,?)""",
            (cat, body["title"], body.get("price"), body.get("url"), "manual",
             body.get("condition", "new"), json.dumps(specs, ensure_ascii=False), now))
    con.commit()
    return jsonify(_build(con))


@app.patch("/api/build/<int:iid>")
def build_patch(iid):
    con = db.connect()
    body = request.get_json(force=True)
    row = con.execute("SELECT * FROM build_items WHERE id=?", (iid,)).fetchone()
    if not row:
        abort(404)
    if "specs" in body:
        specs = {**json.loads(row["specs"]), **body["specs"]}
        specs = {k: v for k, v in specs.items() if v not in (None, "")}
        con.execute("UPDATE build_items SET specs=? WHERE id=?", (json.dumps(specs, ensure_ascii=False), iid))
    if "locked" in body:
        con.execute("UPDATE build_items SET locked=? WHERE id=?", (1 if body["locked"] else 0, iid))
    for k in ("qty", "price", "title"):
        if k in body:
            con.execute(f"UPDATE build_items SET {k}=? WHERE id=?", (body[k], iid))
    con.commit()
    return jsonify(_build(con))


@app.delete("/api/build/<int:iid>")
def build_delete(iid):
    con = db.connect()
    con.execute("DELETE FROM build_items WHERE id=?", (iid,))
    con.commit()
    return jsonify(_build(con))


def _flag(v) -> bool:
    return str(v).lower() in ("1", "true", "yes", "sim")


@app.get("/api/autobuild")
def autobuild_preview():
    a = request.args
    return jsonify(autobuild.autobuild(float(a.get("budget", 2500)), _flag(a.get("used", "0")),
                                       mode=a.get("mode", "value")))


@app.post("/api/autobuild")
def autobuild_apply():
    body = request.get_json(force=True)
    res = autobuild.apply(float(body.get("budget", 2500)), bool(body.get("used")), body.get("mode", "value"))
    res.pop("check", None)
    return jsonify({**_build(db.connect()), "autobuild": res})


@app.get("/api/searches")
def searches_get():
    return jsonify(collector.load_config())


@app.put("/api/searches")
def searches_put():
    body = request.get_json(force=True)
    if not isinstance(body.get("searches"), list):
        abort(400)
    collector.SEARCHES.write_text(json.dumps(body, ensure_ascii=False, indent=2))
    return jsonify(body)


@app.post("/api/collect")
def collect():
    if not _running.acquire(blocking=False):
        return jsonify({"started": False, "running": True}), 409

    def job():
        try:
            collector.collect()
        finally:
            _running.release()

    threading.Thread(target=job, daemon=True).start()
    return jsonify({"started": True})


@app.get("/api/status")
def status():
    return jsonify({"running": _running.locked(), "last_run": _last_run(db.connect())})


def main():
    logging.basicConfig(level=logging.INFO)
    import os
    app.run(host="127.0.0.1", port=int(os.environ.get("PCB_PORT", 8765)), debug=False)


if __name__ == "__main__":
    main()

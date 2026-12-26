"""SQLite storage: offers, price history, build list."""
from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime
from pathlib import Path

from .models import Offer

import os

DB_PATH = Path(os.environ.get("PCB_DB") or Path(__file__).resolve().parent.parent / "data" / "pcbuilder.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS offers (
    id          INTEGER PRIMARY KEY,
    source      TEXT NOT NULL,
    url         TEXT NOT NULL UNIQUE,
    title       TEXT NOT NULL,
    category    TEXT NOT NULL,
    condition   TEXT NOT NULL DEFAULT 'new',
    price       REAL NOT NULL,
    old_price   REAL,
    in_stock    INTEGER,
    image       TEXT,
    location    TEXT,
    query       TEXT,
    specs       TEXT NOT NULL DEFAULT '{}',
    first_seen  TEXT NOT NULL,
    last_seen   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_offers_cat ON offers(category, last_seen);

CREATE TABLE IF NOT EXISTS price_history (
    offer_id INTEGER NOT NULL REFERENCES offers(id) ON DELETE CASCADE,
    day      TEXT NOT NULL,
    price    REAL NOT NULL,
    PRIMARY KEY (offer_id, day)
);

-- The "montagem": one row per part saved by the user.
CREATE TABLE IF NOT EXISTS build_items (
    id        INTEGER PRIMARY KEY,
    category  TEXT NOT NULL,
    offer_id  INTEGER REFERENCES offers(id) ON DELETE SET NULL,
    title     TEXT NOT NULL,
    price     REAL,
    url       TEXT,
    source    TEXT,
    condition TEXT,
    specs     TEXT NOT NULL DEFAULT '{}',   -- user can edit/override
    qty       INTEGER NOT NULL DEFAULT 1,
    added_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS runs (
    id        INTEGER PRIMARY KEY,
    started   TEXT NOT NULL,
    finished  TEXT,
    n_offers  INTEGER,
    errors    TEXT
);
"""


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript(SCHEMA)
    cols = {r[1] for r in con.execute("PRAGMA table_info(build_items)")}
    if "locked" not in cols:
        con.execute("ALTER TABLE build_items ADD COLUMN locked INTEGER NOT NULL DEFAULT 0")
    return con


def upsert_offer(con: sqlite3.Connection, o: Offer) -> int:
    now = datetime.now().isoformat(timespec="seconds")
    today = date.today().isoformat()
    row = con.execute("SELECT id FROM offers WHERE url = ?", (o.url,)).fetchone()
    vals = (o.source, o.title, o.category, o.condition, o.price, o.old_price,
            None if o.in_stock is None else int(o.in_stock), o.image, o.location,
            o.query, json.dumps(o.specs, ensure_ascii=False))
    if row:
        oid = row["id"]
        con.execute(
            """UPDATE offers SET source=?, title=?, category=?, condition=?, price=?,
               old_price=?, in_stock=?, image=?, location=?, query=?, specs=?, last_seen=?
               WHERE id=?""", vals + (now, oid))
    else:
        oid = con.execute(
            """INSERT INTO offers (source, title, category, condition, price, old_price,
               in_stock, image, location, query, specs, url, first_seen, last_seen)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            vals + (o.url, now, now)).lastrowid
    con.execute(
        "INSERT OR REPLACE INTO price_history (offer_id, day, price) VALUES (?,?,?)",
        (oid, today, o.price))
    return oid


def row_to_dict(r: sqlite3.Row) -> dict:
    d = dict(r)
    if "specs" in d and isinstance(d["specs"], str):
        d["specs"] = json.loads(d["specs"] or "{}")
    return d

"""SQLite tabloları ve istek başına bağlantı yönetimi."""

import sqlite3
from threading import Lock

from flask import abort, current_app, g

import vision

schema = """
CREATE TABLE IF NOT EXISTS announcement(item INTEGER PRIMARY KEY, token TEXT UNIQUE NOT NULL, zone TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS device(endpoint TEXT PRIMARY KEY,owner INTEGER NOT NULL,data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS alert(id INTEGER PRIMARY KEY,owner INTEGER,body TEXT,destination TEXT,seen INTEGER DEFAULT 0,stamp TEXT DEFAULT(datetime('now','localtime')));
CREATE INDEX IF NOT EXISTS alert_inbox ON alert(owner,seen,id);
CREATE TABLE IF NOT EXISTS student(id INTEGER PRIMARY KEY,num TEXT UNIQUE,fullname TEXT,pw TEXT);
CREATE TABLE IF NOT EXISTS item(id INTEGER PRIMARY KEY,owner INTEGER,kind TEXT,title TEXT,
 category TEXT,color TEXT,place TEXT,stamp TEXT,detail TEXT,image BLOB,hist TEXT,visual BLOB,closed INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS claim(id INTEGER PRIMARY KEY,lost INTEGER,found INTEGER,proof TEXT,
 state TEXT DEFAULT 'Bekliyor',UNIQUE(lost,found));
CREATE TABLE IF NOT EXISTS message(id INTEGER PRIMARY KEY,room INTEGER,sender INTEGER,body TEXT,
 sent TEXT DEFAULT (datetime('now','localtime')));
"""


def sql(query, *params):
    return g.db.execute(query, params)


def one(query, *params):
    result = sql(query, *params).fetchone()
    if not result:
        abort(404)
    return result


ready = set()
init_lock = Lock()


def connect():
    g.db = sqlite3.connect(current_app.config["DATABASE"])
    g.db.row_factory = sqlite3.Row
    with init_lock:
        path = current_app.config["DATABASE"]
        if path not in ready:
            g.db.executescript(schema)
            migrate(g.db)
            ready.add(path)


def close(error):
    if "db" in g:
        g.db.close()


def migrate(db):
    """Önceki CLIP vektörlerini ilk açılışta bir defa yenile."""
    if db.execute("PRAGMA user_version").fetchone()[0] >= 1:
        return
    with db:
        db.execute("BEGIN IMMEDIATE")
        if "visual" not in {r[1] for r in db.execute("PRAGMA table_info(item)")}:
            db.execute("ALTER TABLE item ADD COLUMN visual BLOB")
        rows = db.execute(
            "SELECT id,image FROM item WHERE closed=0 AND image IS NOT NULL"
        )
        for item_id, data in rows:
            db.execute(
                "UPDATE item SET visual=? WHERE id=?", (vision.encode(data), item_id)
            )
        db.execute("PRAGMA user_version=1")

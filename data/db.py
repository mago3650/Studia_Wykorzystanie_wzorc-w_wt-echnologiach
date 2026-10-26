"""Warstwa bazy danych LAB01 (SQLite).

Odpowiedniki pojec z instrukcji:
  strony   -> WordPress "Strony" (w tym szkic planu),
  warsztaty-> tresc strony Warsztaty (sekcje H2 + FAQ w HTML),
  menu     -> reczne menu nawigacyjne motywu blokowego,
  settings -> Ustawienia / Ogolne i Czytanie,
  users    -> Uzytkownicy z rola Administrator albo Redaktor.
"""

import os
import sqlite3

import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL UNIQUE,
    email         TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL DEFAULT 'editor',
    email_enabled INTEGER NOT NULL DEFAULT 0,
    created_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS pages (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    slug       TEXT NOT NULL UNIQUE,
    title      TEXT NOT NULL,
    content    TEXT NOT NULL DEFAULT '',
    status     TEXT NOT NULL DEFAULT 'draft',
    is_front   INTEGER NOT NULL DEFAULT 0,
    sort_order INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS workshops (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT NOT NULL,
    date_text   TEXT NOT NULL,
    time_text   TEXT NOT NULL,
    place       TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    faq_html    TEXT NOT NULL DEFAULT '',
    sort_order  INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS menu_items (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    label      TEXT NOT NULL,
    url        TEXT NOT NULL,
    sort_order INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""

DEFAULT_SETTINGS = {
    "site_title": config.NAZWA_WITRYNY,
    "language": config.JEZYK,
    "timezone": config.STREFA_CZASOWA,
    "front_page_id": "",
    "posts_page_id": "",          # pole "Strona z wpisami" pozostaje puste
    "show_on_front": "page",      # statyczna strona glowna
    "submitter": "-".join(config.NAZWISKA),
}


def get_db():
    """Polaczenie z baza dla biezacego zadania (Flask 'g')."""
    from flask import g

    if "db" not in g:
        os.makedirs(os.path.dirname(config.DB_PATH), exist_ok=True)
        g.db = sqlite3.connect(config.DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(exc=None):
    from flask import g

    db = g.pop("db", None)
    if db is not None:
        db.close()


def connect_direct():
    """Polaczenie poza kontekstem zadania (np. seed, eksport ZIP)."""
    os.makedirs(os.path.dirname(config.DB_PATH), exist_ok=True)
    conn = sqlite3.connect(config.DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_schema(conn):
    conn.executescript(SCHEMA)
    for key, value in DEFAULT_SETTINGS.items():
        conn.execute(
            "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
            (key, value),
        )
    conn.commit()


# --- odczyty pomocnicze -------------------------------------------------------

def get_setting(conn, key, default=""):
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else default


def get_settings(conn):
    return {row["key"]: row["value"] for row in conn.execute("SELECT * FROM settings")}


def front_page(conn):
    front_id = get_setting(conn, "front_page_id")
    if front_id:
        row = conn.execute(
            "SELECT * FROM pages WHERE id = ? AND status = 'publish'", (front_id,)
        ).fetchone()
        if row:
            return row
    return conn.execute(
        "SELECT * FROM pages WHERE is_front = 1 AND status = 'publish' LIMIT 1"
    ).fetchone()


def published_pages(conn):
    return conn.execute(
        "SELECT * FROM pages WHERE status = 'publish' ORDER BY sort_order, id"
    ).fetchall()


def page_by_slug(conn, slug):
    return conn.execute("SELECT * FROM pages WHERE slug = ?", (slug,)).fetchone()


def menu(conn):
    return conn.execute(
        "SELECT * FROM menu_items ORDER BY sort_order, id"
    ).fetchall()


def workshops(conn):
    return conn.execute(
        "SELECT * FROM workshops ORDER BY sort_order, id"
    ).fetchall()

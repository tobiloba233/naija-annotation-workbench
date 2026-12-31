"""SQLite storage for the annotation workbench (stdlib sqlite3 only).

Multimodal schema: every item has a modality (text|image|audio|video).
Media items point at a file under data/media/ via media_path (relative to
that directory) and may carry duration_sec. Modality-specific annotation
fields (caption, transcript, activity, segment bounds, ...) live in the
annotations.payload JSON column so each modality can evolve without schema
churn; exports flatten the payload into clean columns.

Seeding is idempotent and additive:
- 157 authored text items (data/seed_items.py)
- 26 synthetic seed media items (data/seed_media.py + generate_seed_media.py)
- any extra media listed in data/media/manifest.json (e.g. TTS speech clips
  or AI-generated images added later) — entries whose media_path is already
  in the DB are skipped, so re-running never duplicates items.
Human annotations are never seeded.
"""

from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path

from data.seed_items import SEED_ITEMS
from data.seed_media import SEED_MEDIA
from app.prelabel import heuristic_media_prelabel, heuristic_prelabel

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = Path(os.environ.get("WORKBENCH_DB", ROOT / "data" / "workbench.db"))
MEDIA_DIR = Path(os.environ.get("WORKBENCH_MEDIA", ROOT / "data" / "media"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    text TEXT NOT NULL,
    topic TEXT NOT NULL DEFAULT 'general',
    source TEXT NOT NULL DEFAULT 'authored-seed',
    modality TEXT NOT NULL DEFAULT 'text',
    media_path TEXT,
    duration_sec REAL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS prelabels (
    item_id INTEGER PRIMARY KEY REFERENCES items(id),
    label TEXT NOT NULL,
    confidence REAL NOT NULL,
    rationale TEXT NOT NULL,
    source TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS annotations (
    item_id INTEGER PRIMARY KEY REFERENCES items(id),
    label TEXT NOT NULL,
    confidence INTEGER NOT NULL CHECK (confidence BETWEEN 1 AND 5),
    ambiguous INTEGER NOT NULL DEFAULT 0,
    contains_sarcasm INTEGER NOT NULL DEFAULT 0,
    code_switching INTEGER NOT NULL DEFAULT 0,
    notes TEXT NOT NULL DEFAULT '',
    payload TEXT NOT NULL DEFAULT '{}',
    annotator TEXT NOT NULL DEFAULT 'Ryomen',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);
"""

# Columns added after v1; applied to pre-existing databases in place.
_MIGRATIONS = {
    "items": {"modality": "TEXT NOT NULL DEFAULT 'text'",
              "media_path": "TEXT", "duration_sec": "REAL"},
    "annotations": {"payload": "TEXT NOT NULL DEFAULT '{}'"},
}


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _migrate(conn: sqlite3.Connection) -> None:
    for table, columns in _MIGRATIONS.items():
        existing = {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}
        for name, decl in columns.items():
            if name not in existing:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {decl}")


def _insert_prelabel(conn, item_id: int, pre: dict) -> None:
    conn.execute(
        "INSERT INTO prelabels (item_id, label, confidence, rationale, source)"
        " VALUES (?, ?, ?, ?, ?)",
        (item_id, pre["label"], pre["confidence"], pre["rationale"], pre["source"]),
    )


def _seed_text(conn) -> None:
    if conn.execute("SELECT COUNT(*) FROM items WHERE modality='text'").fetchone()[0]:
        return
    for text, topic in SEED_ITEMS:
        cur = conn.execute(
            "INSERT INTO items (text, topic, modality) VALUES (?, ?, 'text')",
            (text, topic),
        )
        _insert_prelabel(conn, cur.lastrowid, heuristic_prelabel(text))


def _seed_media(conn) -> None:
    """Add seed media items whose files exist and aren't in the DB yet."""
    known = {r[0] for r in conn.execute(
        "SELECT media_path FROM items WHERE media_path IS NOT NULL")}
    for filename, modality, topic, prompt, duration in SEED_MEDIA:
        if filename in known or not (MEDIA_DIR / filename).exists():
            continue
        cur = conn.execute(
            "INSERT INTO items (text, topic, source, modality, media_path, duration_sec)"
            " VALUES (?, ?, 'synthetic-seed', ?, ?, ?)",
            (prompt, topic, modality, filename, duration),
        )
        _insert_prelabel(conn, cur.lastrowid,
                         heuristic_media_prelabel(modality, filename, topic))


def _seed_manifest(conn) -> None:
    """Pick up extra media from data/media/manifest.json if present.

    Manifest format: a JSON list of objects with keys
    file, modality, and optional topic, text/prompt, duration_sec, source.
    Idempotent: entries already in the DB (by media_path) are skipped.
    """
    manifest_path = MEDIA_DIR / "manifest.json"
    if not manifest_path.exists():
        return
    try:
        entries = json.loads(manifest_path.read_text())
    except (json.JSONDecodeError, OSError):
        return
    known = {r[0] for r in conn.execute(
        "SELECT media_path FROM items WHERE media_path IS NOT NULL")}
    for entry in entries if isinstance(entries, list) else []:
        if not isinstance(entry, dict):
            continue
        filename = str(entry.get("file", "")).strip()
        modality = str(entry.get("modality", "")).strip().lower()
        if (not filename or filename in known
                or modality not in ("image", "audio", "video")
                or not (MEDIA_DIR / filename).exists()):
            continue
        topic = str(entry.get("topic") or f"{modality} annotation")
        prompt = str(entry.get("text") or entry.get("prompt")
                     or f"Annotate this {modality} item.")
        duration = entry.get("duration_sec")
        cur = conn.execute(
            "INSERT INTO items (text, topic, source, modality, media_path, duration_sec)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (prompt, topic, str(entry.get("source") or "manifest-media"),
             modality, filename,
             float(duration) if isinstance(duration, (int, float)) else None),
        )
        _insert_prelabel(conn, cur.lastrowid,
                         heuristic_media_prelabel(modality, filename, topic))


def init_db() -> None:
    """Create/migrate tables and seed text + media items idempotently."""
    MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    with connect() as conn:
        conn.executescript(SCHEMA)
        _migrate(conn)
        _seed_text(conn)
        _seed_media(conn)
        _seed_manifest(conn)

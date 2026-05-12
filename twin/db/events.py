import sqlite3
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional, Dict, Any

TWIN_DIR = Path.home() / ".twin"
EVENTS_DB = TWIN_DIR / "events.db"


def get_db() -> sqlite3.Connection:
    TWIN_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(EVENTS_DB))
    conn.row_factory = sqlite3.Row
    return conn


def init_schema() -> None:
    conn = get_db()
    conn.executescript('''
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            source TEXT NOT NULL,
            content TEXT NOT NULL,
            summary TEXT,
            concept_ids TEXT,
            embedding_id TEXT
        );

        CREATE TABLE IF NOT EXISTS concepts (
            id TEXT PRIMARY KEY,
            label TEXT NOT NULL,
            weight REAL DEFAULT 1.0,
            attention_duration INTEGER DEFAULT 0,
            revisit_count INTEGER DEFAULT 0,
            last_seen TEXT,
            first_seen TEXT,
            embedding_id TEXT
        );

        CREATE TABLE IF NOT EXISTS concept_links (
            concept_a TEXT,
            concept_b TEXT,
            strength REAL DEFAULT 0.5,
            reason TEXT,
            created TEXT,
            PRIMARY KEY (concept_a, concept_b)
        );
    ''')
    conn.commit()
    conn.close()


def log_event(
    source: str,
    content: str,
    summary: Optional[str] = None,
    concept_ids: Optional[List[str]] = None,
    embedding_id: Optional[str] = None
) -> int:
    conn = get_db()
    cursor = conn.execute(
        '''INSERT INTO events (timestamp, source, content, summary, concept_ids, embedding_id)
           VALUES (?, ?, ?, ?, ?, ?)''',
        (
            datetime.now(timezone.utc).isoformat(),
            source,
            content,
            summary,
            json.dumps(concept_ids) if concept_ids else None,
            embedding_id
        )
    )
    event_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return event_id


def get_recent_events(n: int = 50) -> List[Dict[str, Any]]:
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM events ORDER BY timestamp DESC LIMIT ?",
        (n,)
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_events_since(minutes: int = 120) -> List[Dict[str, Any]]:
    from datetime import timedelta
    cutoff = (datetime.now(timezone.utc) - timedelta(minutes=minutes)).isoformat()
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM events WHERE timestamp > ? ORDER BY timestamp DESC",
        (cutoff,)
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]


def upsert_concept(
    concept_id: str,
    label: str,
    weight: float = 1.0,
    embedding_id: Optional[str] = None
) -> None:
    conn = get_db()
    now = datetime.now(timezone.utc).isoformat()
    conn.execute(
        '''INSERT INTO concepts (id, label, weight, first_seen, last_seen, embedding_id)
           VALUES (?, ?, ?, ?, ?, ?)
           ON CONFLICT(id) DO UPDATE SET
           weight = excluded.weight,
           last_seen = excluded.last_seen,
           revisit_count = revisit_count + 1,
           embedding_id = COALESCE(excluded.embedding_id, concepts.embedding_id)''',
        (concept_id, label, weight, now, now, embedding_id)
    )
    conn.commit()
    conn.close()


def get_concepts(limit: int = 100) -> List[Dict[str, Any]]:
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM concepts ORDER BY weight DESC LIMIT ?",
        (limit,)
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]


def link_concepts(a: str, b: str, strength: float = 0.5, reason: Optional[str] = None) -> None:
    conn = get_db()
    now = datetime.now(timezone.utc).isoformat()
    conn.execute(
        '''INSERT INTO concept_links (concept_a, concept_b, strength, reason, created)
           VALUES (?, ?, ?, ?, ?)
           ON CONFLICT(concept_a, concept_b) DO UPDATE SET
           strength = excluded.strength,
           reason = COALESCE(excluded.reason, concept_links.reason)''',
        (a, b, strength, reason, now)
    )
    conn.commit()
    conn.close()

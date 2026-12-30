"""Cache temporário em SQLite separado do Knowledge Engine persistente."""
import json
from pathlib import Path
import sqlite3
import threading
import time

_CACHE_SCHEMA = """
CREATE TABLE IF NOT EXISTS web_cache (
    cache_key   TEXT PRIMARY KEY,
    kind        TEXT NOT NULL,
    payload     TEXT NOT NULL,
    expires_at  REAL NOT NULL,
    created_at  REAL NOT NULL
);
"""


class ResearchCache:
    """Cache leve com TTL e contagem de hits/misses para evitar buscas repetidas."""

    def __init__(self, db_path: Path | str = ":memory:", *, default_ttl_s: float = 1800.0) -> None:
        self._is_memory = str(db_path) == ":memory:"
        if not self._is_memory:
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._default_ttl_s = max(1.0, float(default_ttl_s))
        self._lock = threading.Lock()
        self._hits = 0
        self._misses = 0
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self._conn.execute("PRAGMA busy_timeout = 3000")
        self._conn.executescript(_CACHE_SCHEMA)

    def get(self, key: str) -> dict | list | None:
        now = time.time()
        with self._lock:
            row = self._conn.execute(
                "SELECT payload, expires_at FROM web_cache WHERE cache_key = ?",
                (key,),
            ).fetchone()
            if row is None:
                self._misses += 1
                return None
            if row[1] <= now:
                with self._conn:
                    self._conn.execute("DELETE FROM web_cache WHERE cache_key = ?", (key,))
                self._misses += 1
                return None
            self._hits += 1
        try:
            return json.loads(row[0])
        except ValueError:
            return None

    def set(self, key: str, value: dict | list, *, kind: str = "search", ttl_s: float | None = None) -> None:
        now = time.time()
        ttl = self._default_ttl_s if ttl_s is None else max(0.01, float(ttl_s))
        payload = json.dumps(value, ensure_ascii=False)
        with self._lock, self._conn:
            self._conn.execute(
                """
                INSERT INTO web_cache (cache_key, kind, payload, expires_at, created_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(cache_key) DO UPDATE SET
                    kind=excluded.kind,
                    payload=excluded.payload,
                    expires_at=excluded.expires_at,
                    created_at=excluded.created_at
                """,
                (key, kind, payload, now + ttl, now),
            )

    def purge_expired(self) -> int:
        now = time.time()
        with self._lock, self._conn:
            cur = self._conn.execute("DELETE FROM web_cache WHERE expires_at <= ?", (now,))
            return int(cur.rowcount or 0)

    def stats(self) -> dict[str, int]:
        with self._lock:
            total = self._conn.execute("SELECT COUNT(*) FROM web_cache").fetchone()[0]
            return {
                "entries": int(total),
                "hits": self._hits,
                "misses": self._misses,
            }

    def close(self) -> None:
        with self._lock:
            self._conn.close()


"""Persistência em SQLite. Todo o SQL do projeto fica aqui."""
import sqlite3
import threading
import uuid
from pathlib import Path

from utils.logger import restrict_file_permissions

SCHEMA_VERSION = 2

SCHEMA = """
CREATE TABLE IF NOT EXISTS memories (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    category   TEXT NOT NULL DEFAULT 'geral',
    content    TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS messages (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    role       TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
    content    TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS app_state (
    key        TEXT PRIMARY KEY,
    value      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS schema_migrations (
    version    INTEGER PRIMARY KEY,
    applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_memories_category
ON memories(category);

CREATE INDEX IF NOT EXISTS idx_messages_session
ON messages(session_id, id);
"""


class Database:
    def __init__(self, path: Path | str):
        self._is_memory = str(path) == ":memory:"
        self._path = None if self._is_memory else Path(path)
        if self._path is not None:
            self._path.parent.mkdir(parents=True, exist_ok=True)

        self._lock = threading.Lock()
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._conn.execute("PRAGMA busy_timeout = 5000")
        self._conn.execute("PRAGMA secure_delete = ON")
        if not self._is_memory:
            self._conn.execute("PRAGMA journal_mode = WAL")
        self._conn.executescript(SCHEMA)
        self._apply_migrations()
        if self._path is not None:
            restrict_file_permissions(self._path)

    def _apply_migrations(self) -> None:
        """Aplica migrações incrementais e idempotentes sem perder dados."""
        with self._lock, self._conn:
            applied = {
                row[0]
                for row in self._conn.execute(
                    "SELECT version FROM schema_migrations"
                ).fetchall()
            }
            if 1 not in applied:
                self._conn.execute(
                    "INSERT OR IGNORE INTO schema_migrations (version) VALUES (1)"
                )
            if 2 not in applied:
                cols = {
                    row[1]
                    for row in self._conn.execute("PRAGMA table_info(memories)").fetchall()
                }
                if "importance" not in cols:
                    self._conn.execute(
                        "ALTER TABLE memories ADD COLUMN importance INTEGER NOT NULL DEFAULT 1"
                    )
                if "source" not in cols:
                    self._conn.execute(
                        "ALTER TABLE memories ADD COLUMN source TEXT NOT NULL DEFAULT 'user'"
                    )
                self._conn.execute(
                    "INSERT OR IGNORE INTO schema_migrations (version) VALUES (2)"
                )

    def schema_version(self) -> int:
        with self._lock:
            row = self._conn.execute(
                "SELECT COALESCE(MAX(version), 0) FROM schema_migrations"
            ).fetchone()
        return int(row[0]) if row else 0

    def add_memory(
        self,
        content: str,
        category: str = "geral",
        importance: int = 1,
        source: str = "user",
    ) -> int:
        safe_importance = max(1, min(int(importance), 5))
        with self._lock, self._conn:
            cursor = self._conn.execute(
                """
                INSERT INTO memories (content, category, importance, source)
                VALUES (?, ?, ?, ?)
                """,
                (content, category, safe_importance, source),
            )
        return cursor.lastrowid

    def get_memories(self) -> list[tuple[int, str]]:
        with self._lock:
            return self._conn.execute(
                "SELECT id, content FROM memories ORDER BY id"
            ).fetchall()

    def get_memories_with_categories(self) -> list[tuple[int, str, str]]:
        with self._lock:
            return self._conn.execute(
                """
                SELECT id, category, content
                FROM memories
                ORDER BY id
                """
            ).fetchall()

    def get_memories_detailed(self) -> list[tuple[int, str, str, int, str, str]]:
        """Retorna (id, category, content, importance, source, created_at)."""
        with self._lock:
            return self._conn.execute(
                """
                SELECT id, category, content, importance, source, created_at
                FROM memories
                ORDER BY id
                """
            ).fetchall()

    def delete_memory(self, memory_id: int) -> bool:
        with self._lock, self._conn:
            cursor = self._conn.execute(
                "DELETE FROM memories WHERE id = ?",
                (memory_id,),
            )
        return cursor.rowcount > 0

    def delete_memory_and_set_session(
        self, memory_id: int, new_session_id: str
    ) -> bool:
        """Apaga uma memória e ativa uma nova sessão em transação atômica."""
        with self._lock, self._conn:
            cursor = self._conn.execute(
                "DELETE FROM memories WHERE id = ?",
                (memory_id,),
            )
            if cursor.rowcount == 0:
                return False
            self._conn.execute(
                """
                INSERT INTO app_state (key, value)
                VALUES ('active_session_id', ?)
                ON CONFLICT(key)
                DO UPDATE SET value = excluded.value
                """,
                (new_session_id,),
            )
        return True

    def add_exchange(self, session_id: str, user_text: str, reply: str) -> None:
        with self._lock, self._conn:
            self._conn.executemany(
                """
                INSERT INTO messages (session_id, role, content)
                VALUES (?, ?, ?)
                """,
                [
                    (session_id, "user", user_text),
                    (session_id, "assistant", reply),
                ],
            )

    def get_latest_session_id(self) -> str | None:
        """Retorna a sessão que recebeu a mensagem mais recente."""
        with self._lock:
            row = self._conn.execute(
                """
                SELECT session_id
                FROM messages
                ORDER BY id DESC
                LIMIT 1
                """
            ).fetchone()

        return row[0] if row else None

    def get_active_session_id(self) -> str | None:
        """Retorna a sessão atualmente registrada como ativa."""
        with self._lock:
            row = self._conn.execute(
                """
                SELECT value
                FROM app_state
                WHERE key = 'active_session_id'
                """
            ).fetchone()

        return row[0] if row else None

    def set_active_session_id(self, session_id: str) -> None:
        """Registra a sessão que deverá ser recuperada na próxima inicialização."""
        with self._lock, self._conn:
            self._conn.execute(
                """
                INSERT INTO app_state (key, value)
                VALUES ('active_session_id', ?)
                ON CONFLICT(key)
                DO UPDATE SET value = excluded.value
                """,
                (session_id,),
            )

    def get_or_create_active_session_id(self) -> str:
        """
        Recupera a sessão ativa ou inicializa uma.

        Em bancos antigos, utiliza a última sessão com mensagens.
        Se não houver histórico, cria um novo identificador.
        """
        with self._lock, self._conn:
            row = self._conn.execute(
                "SELECT value FROM app_state WHERE key = 'active_session_id'"
            ).fetchone()

            if row:
                return row[0]

            latest = self._conn.execute(
                """
                SELECT session_id
                FROM messages
                ORDER BY id DESC
                LIMIT 1
                """
            ).fetchone()

            session_id = latest[0] if latest else uuid.uuid4().hex

            self._conn.execute(
                """
                INSERT OR IGNORE INTO app_state (key, value)
                VALUES ('active_session_id', ?)
                """,
                (session_id,),
            )

            # Outro processo pode ter gravado primeiro: vale o que está no banco.
            return self._conn.execute(
                "SELECT value FROM app_state WHERE key = 'active_session_id'"
            ).fetchone()[0]

    def get_messages(
        self,
        session_id: str,
        limit: int = 40,
    ) -> list[dict[str, str]]:
        """Recupera as últimas mensagens de uma sessão em ordem cronológica."""
        if limit <= 0:
            return []

        with self._lock:
            rows = self._conn.execute(
                """
                SELECT role, content
                FROM messages
                WHERE session_id = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (session_id, limit),
            ).fetchall()

        rows.reverse()

        return [
            {"role": role, "content": content}
            for role, content in rows
        ]

    def backup_to(self, destination: Path | str) -> Path:
        """Cria backup consistente do banco usando a API online do SQLite."""
        dest = Path(destination)
        dest.parent.mkdir(parents=True, exist_ok=True)
        with self._lock:
            target = sqlite3.connect(dest)
            try:
                self._conn.backup(target)
            finally:
                target.close()
        restrict_file_permissions(dest)
        return dest

    def health_check(self) -> dict:
        """Verifica integridade rápida e coleta estatísticas do banco."""
        with self._lock:
            check_row = self._conn.execute("PRAGMA quick_check").fetchone()
            memories_count = self._conn.execute(
                "SELECT COUNT(*) FROM memories"
            ).fetchone()[0]
            messages_count = self._conn.execute(
                "SELECT COUNT(*) FROM messages"
            ).fetchone()[0]
            sessions_count = self._conn.execute(
                "SELECT COUNT(DISTINCT session_id) FROM messages"
            ).fetchone()[0]
            version_row = self._conn.execute(
                "SELECT COALESCE(MAX(version), 0) FROM schema_migrations"
            ).fetchone()
        db_size = (
            self._path.stat().st_size
            if self._path is not None and self._path.exists()
            else 0
        )
        return {
            "ok": bool(check_row and check_row[0] == "ok"),
            "integrity": str(check_row[0]) if check_row else "unknown",
            "schema_version": int(version_row[0]) if version_row else 0,
            "memories_count": int(memories_count),
            "messages_count": int(messages_count),
            "sessions_count": int(sessions_count),
            "size_bytes": db_size,
            "in_memory": self._is_memory,
        }

    def close(self) -> None:
        with self._lock:
            self._conn.close()


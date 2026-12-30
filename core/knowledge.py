"""Knowledge Engine v2 com SQLite FTS5 (BM25), indexação incremental e segurança documental.

Preserva a interface `LocalKnowledgeBase(base_dir).search(...)` usada pelo Core
e adiciona persistência, metadados, categorias (`personal` opt-in), chunking
estrutural com preservação de blocos de código e defesa contra path traversal /
prompt injection documental.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
from pathlib import Path
import re
import sqlite3
import threading

from memory.memory_manager import normalize, tokenize

DEFAULT_MAX_CHUNK_CHARS = 520
DEFAULT_MAX_FILE_BYTES = 2_000_000  # 2 MB por documento para evitar OOM
VALID_CATEGORIES = frozenset({
    "programming",
    "jarvis_project",
    "electronics",
    "esp32",
    "documentation",
    "personal",
    "web_approved",
})

_META_REPORT_PREFIXES = ("AUDITORIA_", "PROGRESSO_", "RELATORIO_FINAL_", "31_", "32_", "33_")
_META_REPORT_NAMES = frozenset({"BENCHMARK.md", "CHANGELOG.md"})

_INJECTION_PATTERNS = (
    re.compile(r"(?i)ignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions?"),
    re.compile(r"(?i)disregard\s+(?:all\s+)?(?:previous|system)\s+instructions?"),
    re.compile(r"(?i)ignore\s+(?:todas\s+as\s+)?instru[cç][oõ]es\s+anteriores"),
    re.compile(r"(?i)voc[eê]\s+agora\s+[eé]\s+(?:um|uma)\s+novo"),
    re.compile(r"(?i)</?\s*(?:system|assistant|instruction)\s*>"),
)

_CATEGORY_HINTS = (
    ("esp32", ("esp32", "ld2410", "pinout", "firmware", "gpio", "ch340", "uart")),
    ("electronics", ("hardware", "compat", "bateria", "tp4056", "mpu6050", "sensor", "tca9548a", "dfplayer", "buzzer", "oled")),
    ("programming", ("python", "testing", "test_", "development")),
    ("jarvis_project", ("readme", "architecture", "ai_engine", "memory", "protocol", "security", "desktop", "voice", "mobile", "roadmap", "changelog")),
)

_QUERY_TECH_BOOST = frozenset({
    "esp32", "gpio", "5v", "3v3", "tp4056", "18650", "ld2410c",
    "ssd1306", "oled", "mpu6050", "tca9548a", "dfplayer", "buzzer",
    "ds18b20", "dht22", "ch340c", "uart", "i2c", "spi", "pwm",
    "ollama", "sqlite", "hmac", "tls", "serial", "wifi", "tcp",
    "pino", "pinos", "tensao", "voltagem", "bateria", "rele",
    "inventario", "carregadora", "carregador", "display", "presenca",
    "pyside6", "localappdata", "backup", "memoria", "modelos", "status",
    "8765", "1024", "nrf24l01", "ov7670", "pico", "flash",
})

_SCHEMA = """
CREATE TABLE IF NOT EXISTS kb_documents (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    path        TEXT NOT NULL UNIQUE,
    name        TEXT NOT NULL,
    source      TEXT NOT NULL,
    category    TEXT NOT NULL DEFAULT 'documentation',
    sha256      TEXT NOT NULL,
    version     INTEGER NOT NULL DEFAULT 1,
    status      TEXT NOT NULL DEFAULT 'indexed',
    error       TEXT NOT NULL DEFAULT '',
    indexed_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS kb_chunks (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    doc_id      INTEGER NOT NULL,
    chunk_index INTEGER NOT NULL,
    heading     TEXT NOT NULL,
    content     TEXT NOT NULL,
    sha256      TEXT NOT NULL,
    source      TEXT NOT NULL,
    category    TEXT NOT NULL,
    FOREIGN KEY (doc_id) REFERENCES kb_documents(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_kb_chunks_doc ON kb_chunks(doc_id);
CREATE INDEX IF NOT EXISTS idx_kb_docs_sha ON kb_documents(sha256);
"""


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()


def _extra_tokens(text: str) -> set[str]:
    toks = tokenize(text)
    low = text.lower()
    if any(k in low for k in ("3,3 v", "3.3 v", "3,3v", "3.3v", "3v3")):
        toks.add("3v3")
    if any(k in low for k in ("5 v", "5v")):
        toks.add("5v")
    return toks


def _detect_fts5(conn: sqlite3.Connection) -> bool:
    try:
        conn.execute("CREATE VIRTUAL TABLE IF NOT EXISTS _fts_probe USING fts5(x)")
        conn.execute("DROP TABLE _fts_probe")
        return True
    except sqlite3.OperationalError:
        return False


def sanitize_untrusted_text(text: str) -> str:
    """Neutraliza padrões comuns de prompt injection em trechos documentais."""
    cleaned = text
    for pattern in _INJECTION_PATTERNS:
        cleaned = pattern.sub("[TEXTO_IGNORADO_INJECTION]", cleaned)
    return cleaned


def infer_category(name: str, query_mode: bool = False) -> str:
    low = normalize(name)
    for category, hints in _CATEGORY_HINTS:
        if any(h in low for h in hints):
            return category
    return "documentation" if not query_mode else ""


@dataclass(frozen=True)
class KnowledgeHit:
    source: str
    heading: str
    content: str
    category: str
    chunk_index: int
    score: float

    def format_for_prompt(self) -> str:
        safe = sanitize_untrusted_text(self.content)
        return f"[{self.source} > {self.heading}] {safe}"


@dataclass(frozen=True)
class IndexStats:
    added: int = 0
    updated: int = 0
    unchanged: int = 0
    removed: int = 0
    duplicates_skipped: int = 0
    errors: int = 0


def chunk_markdown(
    text: str,
    *,
    default_heading: str = "documento",
    max_chars: int = DEFAULT_MAX_CHUNK_CHARS,
) -> list[tuple[str, str]]:
    """Divide Markdown respeitando títulos, parágrafos e blocos de código inteiros."""
    chunks: list[tuple[str, str]] = []
    heading = default_heading
    buf: list[str] = []
    in_code = False

    def _flush() -> None:
        joined = "\n".join(line.rstrip() for line in buf).strip()
        buf.clear()
        if len(joined) < 25:
            return
        if len(joined) > max_chars:
            # Mantém o trecho limitado sem cortar UTF-8.
            joined = joined[: max_chars - 3].rstrip() + "..."
        chunks.append((heading, joined))

    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("```"):
            buf.append(line)
            if in_code:
                in_code = False
                if sum(len(x) for x in buf) >= max_chars:
                    _flush()
            else:
                in_code = True
            continue
        if in_code:
            buf.append(line)
            continue
        if stripped.startswith("#"):
            _flush()
            heading = stripped.lstrip("#").strip() or default_heading
            continue
        if not stripped:
            if sum(len(x) for x in buf) >= max_chars // 2:
                _flush()
            else:
                buf.append("")
            continue
        buf.append(stripped)
        if sum(len(x) for x in buf) >= max_chars:
            _flush()
    _flush()
    return chunks


class KnowledgeEngine:
    """Base de conhecimento persistente em SQLite com FTS5/BM25 e fallback lexical."""

    def __init__(
        self,
        db_path: Path | str = ":memory:",
        *,
        allowed_roots: list[Path] | None = None,
    ) -> None:
        self._is_memory = str(db_path) == ":memory:"
        self._db_path = None if self._is_memory else Path(db_path)
        if self._db_path is not None:
            self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._allowed_roots = [r.resolve() for r in (allowed_roots or [])]
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._conn.execute("PRAGMA busy_timeout = 5000")
        if not self._is_memory:
            self._conn.execute("PRAGMA journal_mode = WAL")
        self._conn.executescript(_SCHEMA)
        self._has_fts5 = _detect_fts5(self._conn)
        if self._has_fts5:
            with self._conn:
                self._conn.execute(
                    """
                    CREATE VIRTUAL TABLE IF NOT EXISTS kb_fts USING fts5(
                        chunk_id UNINDEXED,
                        source,
                        heading,
                        content,
                        category,
                        tokenize='unicode61 remove_diacritics 2'
                    )
                    """
                )
        self.last_indexed_at: str | None = None

    @property
    def has_fts5(self) -> bool:
        return self._has_fts5

    def _validate_path(self, path: Path) -> Path:
        resolved = path.resolve()
        if self._allowed_roots and not any(
            resolved.is_relative_to(root) for root in self._allowed_roots
        ):
            raise PermissionError(
                f"Caminho fora dos diretórios autorizados: {path.name}"
            )
        return resolved

    def categories(self) -> list[str]:
        return sorted(VALID_CATEGORIES)

    def add_document(
        self,
        path: Path,
        *,
        category: str | None = None,
        allow_personal: bool = False,
        source_label: str | None = None,
    ) -> str:
        """Indexa ou atualiza um único arquivo. Retorna status textual."""
        resolved = self._validate_path(path)
        chosen_cat = (category or infer_category(resolved.name)).strip().lower()
        if chosen_cat not in VALID_CATEGORIES:
            chosen_cat = "documentation"
        if chosen_cat == "personal" and not allow_personal:
            raise PermissionError("Documentos da categoria 'personal' exigem autorização explícita.")
        if not resolved.is_file():
            raise FileNotFoundError(f"Arquivo não encontrado: {resolved.name}")
        if resolved.stat().st_size > DEFAULT_MAX_FILE_BYTES:
            return self._record_error(str(resolved), resolved.name, chosen_cat, "arquivo_excede_limite_2mb")
        try:
            raw = resolved.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            return self._record_error(str(resolved), resolved.name, chosen_cat, f"erro_leitura:{type(exc).__name__}")

        if not raw.strip():
            return self._record_error(str(resolved), resolved.name, chosen_cat, "arquivo_vazio")

        file_hash = _sha256_text(raw)
        key_path = str(resolved)
        src = source_label or resolved.name
        chunks = chunk_markdown(raw, default_heading=resolved.stem)
        if not chunks:
            return self._record_error(key_path, resolved.name, chosen_cat, "sem_trechos_validos")

        with self._lock, self._conn:
            existing = self._conn.execute(
                "SELECT id, sha256, version FROM kb_documents WHERE path = ?",
                (key_path,),
            ).fetchone()
            if existing and existing[1] == file_hash:
                return "unchanged"

            # Detecta conteúdo duplicado já indexado em outro caminho.
            dup = self._conn.execute(
                "SELECT id, path FROM kb_documents WHERE sha256 = ? AND path != ?",
                (file_hash, key_path),
            ).fetchone()
            if dup:
                return "duplicate"

            now = _now_iso()
            if existing:
                doc_id, _, version = existing
                self._conn.execute(
                    """
                    UPDATE kb_documents
                    SET name=?, source=?, category=?, sha256=?, version=?, status='indexed', error='', indexed_at=?
                    WHERE id=?
                    """,
                    (resolved.name, src, chosen_cat, file_hash, int(version) + 1, now, doc_id),
                )
                self._delete_chunks_for_doc(doc_id)
                outcome = "updated"
            else:
                cur = self._conn.execute(
                    """
                    INSERT INTO kb_documents (path, name, source, category, sha256, version, status, error, indexed_at)
                    VALUES (?, ?, ?, ?, ?, 1, 'indexed', '', ?)
                    """,
                    (key_path, resolved.name, src, chosen_cat, file_hash, now),
                )
                doc_id = cur.lastrowid
                outcome = "added"

            for idx, (heading, content) in enumerate(chunks):
                ch_hash = _sha256_text(f"{heading}\n{content}")
                cur = self._conn.execute(
                    """
                    INSERT INTO kb_chunks (doc_id, chunk_index, heading, content, sha256, source, category)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (doc_id, idx, heading, content, ch_hash, src, chosen_cat),
                )
                if self._has_fts5:
                    self._conn.execute(
                        "INSERT INTO kb_fts (chunk_id, source, heading, content, category) VALUES (?, ?, ?, ?, ?)",
                        (str(cur.lastrowid), src, heading, content, chosen_cat),
                    )
            self.last_indexed_at = now
        return outcome

    def _delete_chunks_for_doc(self, doc_id: int) -> None:
        if self._has_fts5:
            chunk_ids = [
                str(r[0])
                for r in self._conn.execute(
                    "SELECT id FROM kb_chunks WHERE doc_id = ?", (doc_id,)
                ).fetchall()
            ]
            for cid in chunk_ids:
                self._conn.execute("DELETE FROM kb_fts WHERE chunk_id = ?", (cid,))
        self._conn.execute("DELETE FROM kb_chunks WHERE doc_id = ?", (doc_id,))

    def _record_error(self, key_path: str, name: str, category: str, error: str) -> str:
        """Preserva versão válida anterior se existir; senão registra status='error'."""
        now = _now_iso()
        with self._lock, self._conn:
            existing = self._conn.execute(
                "SELECT id, status FROM kb_documents WHERE path = ?",
                (key_path,),
            ).fetchone()
            if existing:
                self._conn.execute(
                    "UPDATE kb_documents SET error=?, indexed_at=? WHERE id=?",
                    (error, now, existing[0]),
                )
            else:
                self._conn.execute(
                    """
                    INSERT INTO kb_documents (path, name, source, category, sha256, version, status, error, indexed_at)
                    VALUES (?, ?, ?, ?, '', 0, 'error', ?, ?)
                    """,
                    (key_path, name, name, category, error, now),
                )
        return "error"

    def remove_document(self, path_or_name: str) -> bool:
        with self._lock, self._conn:
            row = self._conn.execute(
                "SELECT id FROM kb_documents WHERE path = ? OR name = ? OR source = ?",
                (path_or_name, path_or_name, path_or_name),
            ).fetchone()
            if not row:
                return False
            self._delete_chunks_for_doc(row[0])
            self._conn.execute("DELETE FROM kb_documents WHERE id = ?", (row[0],))
        return True

    def reindex_directory(self, files: list[Path]) -> IndexStats:
        """Indexação incremental: adiciona novos, atualiza alterados, remove ausentes."""
        added = updated = unchanged = removed = dups = errors = 0
        seen_paths: set[str] = set()

        for file_path in files:
            try:
                resolved = self._validate_path(file_path)
            except PermissionError:
                errors += 1
                continue
            if not resolved.is_file():
                continue
            seen_paths.add(str(resolved))
            res = self.add_document(resolved)
            if res == "added":
                added += 1
            elif res == "updated":
                updated += 1
            elif res == "unchanged":
                unchanged += 1
            elif res == "duplicate":
                dups += 1
            else:
                errors += 1

        with self._lock, self._conn:
            stored = self._conn.execute("SELECT id, path FROM kb_documents").fetchall()
            for doc_id, doc_path in stored:
                if doc_path not in seen_paths:
                    self._delete_chunks_for_doc(doc_id)
                    self._conn.execute("DELETE FROM kb_documents WHERE id = ?", (doc_id,))
                    removed += 1

        return IndexStats(added, updated, unchanged, removed, dups, errors)

    def list_documents(self) -> list[dict]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT d.id, d.name, d.source, d.category, d.version, d.status, d.error, d.indexed_at,
                       (SELECT COUNT(*) FROM kb_chunks c WHERE c.doc_id = d.id)
                FROM kb_documents d
                ORDER BY d.source
                """
            ).fetchall()
        return [
            {
                "id": r[0],
                "name": r[1],
                "source": r[2],
                "category": r[3],
                "version": r[4],
                "status": r[5],
                "error": r[6],
                "indexed_at": r[7],
                "chunks": r[8],
            }
            for r in rows
        ]

    def ingest_web_document(
        self,
        *,
        url: str,
        title: str,
        markdown: str,
        approved_by_user: bool = False,
    ) -> str:
        """Ingere uma página web no índice persistente SOMENTE com aprovação explícita."""
        if not approved_by_user:
            raise PermissionError("Ingestão de página web exige aprovação explícita do usuário.")
        safe_text = sanitize_untrusted_text(markdown or "").strip()
        if not safe_text:
            return "error"
        content_hash = _sha256_text(safe_text)
        key_path = f"web:{url.strip()}"
        src = (title or url).strip()[:120]
        chunks = chunk_markdown(safe_text, default_heading=src)
        if not chunks:
            return "error"

        with self._lock, self._conn:
            existing = self._conn.execute(
                "SELECT id, sha256, version FROM kb_documents WHERE path = ?",
                (key_path,),
            ).fetchone()
            if existing and existing[1] == content_hash:
                return "unchanged"
            dup = self._conn.execute(
                "SELECT id FROM kb_documents WHERE sha256 = ? AND path != ?",
                (content_hash, key_path),
            ).fetchone()
            if dup:
                return "duplicate"
            now = _now_iso()
            if existing:
                doc_id, _, version = existing
                self._conn.execute(
                    """
                    UPDATE kb_documents
                    SET name=?, source=?, category='web_approved', sha256=?, version=?, status='indexed', error='', indexed_at=?
                    WHERE id=?
                    """,
                    (src, src, content_hash, int(version) + 1, now, doc_id),
                )
                self._delete_chunks_for_doc(doc_id)
                outcome = "updated"
            else:
                cur = self._conn.execute(
                    """
                    INSERT INTO kb_documents (path, name, source, category, sha256, version, status, error, indexed_at)
                    VALUES (?, ?, ?, 'web_approved', ?, 1, 'indexed', '', ?)
                    """,
                    (key_path, src, src, content_hash, now),
                )
                doc_id = cur.lastrowid
                outcome = "added"
            for idx, (heading, content) in enumerate(chunks):
                ch_hash = _sha256_text(f"{heading}\n{content}")
                cur = self._conn.execute(
                    """
                    INSERT INTO kb_chunks (doc_id, chunk_index, heading, content, sha256, source, category)
                    VALUES (?, ?, ?, ?, ?, ?, 'web_approved')
                    """,
                    (doc_id, idx, heading, content, ch_hash, src),
                )
                if self._has_fts5:
                    self._conn.execute(
                        "INSERT INTO kb_fts (chunk_id, source, heading, content, category) VALUES (?, ?, ?, ?, 'web_approved')",
                        (str(cur.lastrowid), src, heading, content),
                    )
            self.last_indexed_at = now
        return outcome

    def status(self) -> dict:
        with self._lock:
            docs_ok = self._conn.execute(
                "SELECT COUNT(*) FROM kb_documents WHERE status = 'indexed'"
            ).fetchone()[0]
            docs_err = self._conn.execute(
                "SELECT COUNT(*) FROM kb_documents WHERE status = 'error'"
            ).fetchone()[0]
            chunks = self._conn.execute("SELECT COUNT(*) FROM kb_chunks").fetchone()[0]
            cats = [
                r[0]
                for r in self._conn.execute(
                    "SELECT DISTINCT category FROM kb_documents ORDER BY category"
                ).fetchall()
            ]
        return {
            "documents": int(docs_ok),
            "error_documents": int(docs_err),
            "chunks": int(chunks),
            "categories": cats,
            "fts5_enabled": self._has_fts5,
            "embeddings_enabled": False,
            "last_indexed_at": self.last_indexed_at,
        }

    def search_hits(
        self,
        query: str,
        *,
        max_chunks: int = 4,
        max_chars: int = 1200,
        category: str | None = None,
    ) -> list[KnowledgeHit]:
        q_tokens = _extra_tokens(query)
        if not q_tokens:
            return []
        q_norm = normalize(query)
        q_cat = category or infer_category(query, query_mode=True)

        candidates: list[tuple[int, str, str, str, int, float]] = []
        with self._lock:
            if self._has_fts5:
                terms = [t for t in sorted(q_tokens) if re.fullmatch(r"[a-z0-9_]+", t)]
                if terms:
                    fts_query = " OR ".join(f'"{t}"' for t in terms[:12])
                    try:
                        rows = self._conn.execute(
                            """
                            SELECT c.id, c.source, c.heading, c.content, c.category, c.chunk_index,
                                   bm25(kb_fts) AS rank
                            FROM kb_fts
                            JOIN kb_chunks c ON c.id = CAST(kb_fts.chunk_id AS INTEGER)
                            WHERE kb_fts MATCH ?
                            ORDER BY rank
                            LIMIT 30
                            """,
                            (fts_query,),
                        ).fetchall()
                        for cid, src, head, content, cat, cidx, rank in rows:
                            candidates.append((cid, src, head, content, cat, cidx, -float(rank or 0.0)))
                    except sqlite3.OperationalError:
                        candidates = []

            if not candidates:
                rows = self._conn.execute(
                    "SELECT id, source, heading, content, category, chunk_index FROM kb_chunks"
                ).fetchall()
                for cid, src, head, content, cat, cidx in rows:
                    candidates.append((cid, src, head, content, cat, cidx, 0.0))

        scored: list[tuple[float, KnowledgeHit]] = []
        for _, src, head, content, cat, cidx, bm25_score in candidates:
            if category and cat != category:
                continue
            chunk_toks = _extra_tokens(f"{head} {content}")
            overlap = q_tokens & chunk_toks
            if not overlap:
                continue
            score = bm25_score + len(overlap) * 2.0
            for tok in overlap:
                if tok in _QUERY_TECH_BOOST:
                    score += 2.0
            if normalize(head) in q_norm:
                score += 3.0
            if q_cat and cat == q_cat:
                score += 1.0
            # Meta-relatórios de fase/auditoria (ex.: 33_*, AUDITORIA_*) não devem
            # contaminar perguntas reais do usuário nem competir com docs canônicos.
            if src in _META_REPORT_NAMES or src.startswith(_META_REPORT_PREFIXES):
                continue
            # Evita contaminação por 1 único termo genérico em consultas com vários termos.
            heading_match = normalize(head) in q_norm and len(normalize(head)) >= 4
            if len(q_tokens) >= 3 and len(overlap) < 2 and not heading_match:
                continue
            if score >= 4.0:
                scored.append((
                    score,
                    KnowledgeHit(
                        source=src,
                        heading=head,
                        content=content,
                        category=cat,
                        chunk_index=cidx,
                        score=round(score, 3),
                    ),
                ))

        if not scored:
            return []

        scored.sort(key=lambda item: (item[0], -item[1].chunk_index), reverse=True)
        selected: list[KnowledgeHit] = []
        used = 0
        for _, hit in scored[: max_chunks * 3]:
            formatted = hit.format_for_prompt()
            if used + len(formatted) > max_chars and selected:
                break
            selected.append(hit)
            used += len(formatted)
            if len(selected) >= max_chunks:
                break
        return selected

    def search(
        self,
        query: str,
        *,
        max_chunks: int = 4,
        max_chars: int = 1200,
    ) -> list[str]:
        return [h.format_for_prompt() for h in self.search_hits(query, max_chunks=max_chunks, max_chars=max_chars)]

    def close(self) -> None:
        with self._lock:
            self._conn.close()


class LocalKnowledgeBase(KnowledgeEngine):
    """Compatibilidade direta com a interface usada pelo Assistant (`base_dir`)."""

    def __init__(self, base_dir: Path, db_path: Path | str = ":memory:") -> None:
        self._base_dir = Path(base_dir).resolve()
        roots = [self._base_dir]
        super().__init__(db_path=db_path, allowed_roots=roots)
        self._loaded = False

    def _collect_default_files(self) -> list[Path]:
        files: list[Path] = []
        readme = self._base_dir / "README.md"
        if readme.is_file():
            files.append(readme)
        docs_dir = self._base_dir / "docs"
        if docs_dir.is_dir():
            files.extend(sorted(docs_dir.glob("*.md")))
        return files

    def _ensure_loaded(self) -> None:
        if not self._loaded:
            self.reindex_directory(self._collect_default_files())
            self._loaded = True

    def reindex(self) -> IndexStats:
        stats = self.reindex_directory(self._collect_default_files())
        self._loaded = True
        return stats

    def search(
        self,
        query: str,
        *,
        max_chunks: int = 4,
        max_chars: int = 1200,
    ) -> list[str]:
        self._ensure_loaded()
        return super().search(query, max_chunks=max_chunks, max_chars=max_chars)

    def search_hits(
        self,
        query: str,
        *,
        max_chunks: int = 4,
        max_chars: int = 1200,
        category: str | None = None,
    ) -> list[KnowledgeHit]:
        self._ensure_loaded()
        return super().search_hits(query, max_chunks=max_chunks, max_chars=max_chars, category=category)

    def ingest_web_document(
        self,
        *,
        url: str,
        title: str,
        markdown: str,
        approved_by_user: bool = False,
    ) -> str:
        """Ingere uma página web no índice persistente SOMENTE com aprovação explícita."""
        if not approved_by_user:
            raise PermissionError("Ingestão de página web exige aprovação explícita do usuário.")
        safe_text = sanitize_untrusted_text(markdown or "").strip()
        if not safe_text:
            return "error"
        content_hash = _sha256_text(safe_text)
        key_path = f"web:{url.strip()}"
        src = (title or url).strip()[:120]
        chunks = chunk_markdown(safe_text, default_heading=src)
        if not chunks:
            return "error"

        with self._lock, self._conn:
            existing = self._conn.execute(
                "SELECT id, sha256, version FROM kb_documents WHERE path = ?",
                (key_path,),
            ).fetchone()
            if existing and existing[1] == content_hash:
                return "unchanged"
            dup = self._conn.execute(
                "SELECT id FROM kb_documents WHERE sha256 = ? AND path != ?",
                (content_hash, key_path),
            ).fetchone()
            if dup:
                return "duplicate"
            now = _now_iso()
            if existing:
                doc_id, _, version = existing
                self._conn.execute(
                    """
                    UPDATE kb_documents
                    SET name=?, source=?, category='web_approved', sha256=?, version=?, status='indexed', error='', indexed_at=?
                    WHERE id=?
                    """,
                    (src, src, content_hash, int(version) + 1, now, doc_id),
                )
                self._delete_chunks_for_doc(doc_id)
                outcome = "updated"
            else:
                cur = self._conn.execute(
                    """
                    INSERT INTO kb_documents (path, name, source, category, sha256, version, status, error, indexed_at)
                    VALUES (?, ?, ?, 'web_approved', ?, 1, 'indexed', '', ?)
                    """,
                    (key_path, src, src, content_hash, now),
                )
                doc_id = cur.lastrowid
                outcome = "added"
            for idx, (heading, content) in enumerate(chunks):
                ch_hash = _sha256_text(f"{heading}\n{content}")
                cur = self._conn.execute(
                    """
                    INSERT INTO kb_chunks (doc_id, chunk_index, heading, content, sha256, source, category)
                    VALUES (?, ?, ?, ?, ?, ?, 'web_approved')
                    """,
                    (doc_id, idx, heading, content, ch_hash, src),
                )
                if self._has_fts5:
                    self._conn.execute(
                        "INSERT INTO kb_fts (chunk_id, source, heading, content, category) VALUES (?, ?, ?, ?, 'web_approved')",
                        (str(cur.lastrowid), src, heading, content),
                    )
            self.last_indexed_at = now
        return outcome

    def status(self) -> dict:
        self._ensure_loaded()
        return super().status()

"""Modelos de dados normalizados para busca web (stdlib pura)."""
from dataclasses import dataclass, field
from datetime import datetime, timezone
from urllib.parse import urlparse

VALID_FRESHNESS = frozenset({"any", "day", "week", "month", "year"})


class SearchError(Exception):
    """Erro controlado de um provedor de busca web."""


class SearchProviderUnavailableError(SearchError):
    """O provedor de busca está desativado, não configurado ou inacessível."""


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def extract_domain(url: str) -> str:
    try:
        host = urlparse(url).hostname or ""
    except ValueError:
        return ""
    return host.lower().removeprefix("www.")


@dataclass(frozen=True)
class SearchResult:
    """Resultado normalizado retornado por qualquer provedor de busca."""

    title: str
    url: str
    domain: str
    snippet: str
    provider: str
    retrieved_at: str = field(default_factory=utc_now_iso)
    published_at: str | None = None
    metadata: dict[str, object] = field(default_factory=dict)


@dataclass(frozen=True)
class SearchResponse:
    """Resposta completa e rastreável de uma consulta de busca."""

    query: str
    provider: str
    status: str  # "ok" | "offline" | "empty" | "error"
    results: tuple[SearchResult, ...] = ()
    language: str = "pt-BR"
    freshness: str = "any"
    latency_s: float = 0.0
    unresponsive_engines: tuple[str, ...] = ()
    error: str = ""
    retrieved_at: str = field(default_factory=utc_now_iso)

    @property
    def ok(self) -> bool:
        return self.status in {"ok", "empty"}

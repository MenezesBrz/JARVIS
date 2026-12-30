"""Provedor offline explícito (modo local-first padrão)."""
from web_intelligence.models import SearchResponse, VALID_FRESHNESS
from web_intelligence.search.base import SearchProvider


class OfflineSearchProvider(SearchProvider):
    """Nunca realiza acesso à rede; sinaliza explicitamente o modo offline."""

    name = "offline"

    def __init__(self, reason: str = "Web Intelligence desativada (modo local-first).") -> None:
        self._reason = reason

    @property
    def online(self) -> bool:
        return False

    def search(
        self,
        query: str,
        *,
        language: str = "pt-BR",
        freshness: str = "any",
        max_results: int = 5,
    ) -> SearchResponse:
        norm_freshness = freshness if freshness in VALID_FRESHNESS else "any"
        return SearchResponse(
            query=query.strip(),
            provider=self.name,
            status="offline",
            results=(),
            language=language or "pt-BR",
            freshness=norm_freshness,
            latency_s=0.0,
            error=self._reason,
        )

    def health_check(self) -> dict[str, object]:
        return {
            "provider": self.name,
            "online": False,
            "available": False,
            "reason": self._reason,
        }

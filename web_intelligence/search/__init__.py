"""Registro e fábrica de provedores de busca web."""
from config import Settings
from web_intelligence.search.base import SearchProvider
from web_intelligence.search.offline import OfflineSearchProvider
from web_intelligence.search.searxng import SearXNGProvider


def create_search_provider(settings: Settings) -> SearchProvider:
    """Cria o provedor configurado; mantém modo offline seguro por padrão."""
    if not settings.web_enabled:
        return OfflineSearchProvider("Web Intelligence desativada (JARVIS_WEB_ENABLED=false).")

    provider = (settings.web_provider or "offline").strip().lower()
    if provider == "offline":
        return OfflineSearchProvider("Provedor configurado como offline.")

    if provider == "searxng":
        if not settings.searxng_url:
            return OfflineSearchProvider("JARVIS_SEARXNG_URL não configurada; operando em modo offline.")
        try:
            return SearXNGProvider(
                settings.searxng_url,
                timeout=settings.web_timeout,
                engines=settings.searxng_engines,
            )
        except ValueError as exc:
            return OfflineSearchProvider(f"Configuração SearXNG inválida: {exc}")

    return OfflineSearchProvider(f"Provedor de busca desconhecido: {provider}.")


__all__ = [
    "OfflineSearchProvider",
    "SearchProvider",
    "SearXNGProvider",
    "create_search_provider",
]

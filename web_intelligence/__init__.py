"""J.A.R.V.I.S. 3.0 — Web Intelligence Engine (Project A.R.I.A.).

Fase 2: fundação de busca web modular, desativada por padrão (local-first),
sem dependências externas obrigatórias e compatível com Python 3.13 e 3.15.
"""
from web_intelligence.extraction import (
    ExtractedPage,
    ExtractionResult,
    RobotsChecker,
    extract_html,
    fetch_and_extract,
)
from web_intelligence.models import (
    SearchError,
    SearchProviderUnavailableError,
    SearchResponse,
    SearchResult,
    VALID_FRESHNESS,
)
from web_intelligence.search import (
    OfflineSearchProvider,
    SearchProvider,
    SearXNGProvider,
    create_search_provider,
)
from web_intelligence.security import (
    ContentSecurityReport,
    FetchResponse,
    URLSecurityError,
    ValidatedURL,
    fetch_url_safely,
    is_public_ip,
    normalize_and_validate_url,
    sanitize_untrusted_content,
    wrap_untrusted_evidence,
)

__all__ = [
    "ContentSecurityReport",
    "ExtractedPage",
    "ExtractionResult",
    "FetchResponse",
    "OfflineSearchProvider",
    "RobotsChecker",
    "SearchError",
    "SearchProvider",
    "SearchProviderUnavailableError",
    "SearchResponse",
    "SearchResult",
    "SearXNGProvider",
    "URLSecurityError",
    "VALID_FRESHNESS",
    "ValidatedURL",
    "create_search_provider",
    "extract_html",
    "fetch_and_extract",
    "fetch_url_safely",
    "is_public_ip",
    "normalize_and_validate_url",
    "sanitize_untrusted_content",
    "wrap_untrusted_evidence",
]

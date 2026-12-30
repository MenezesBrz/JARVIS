"""Controles de segurança para URLs externas e conteúdo web não confiável."""
from web_intelligence.security.content import (
    ContentSecurityReport,
    sanitize_untrusted_content,
    wrap_untrusted_evidence,
)
from web_intelligence.security.url import (
    FetchResponse,
    URLSecurityError,
    ValidatedURL,
    fetch_url_safely,
    is_public_ip,
    normalize_and_validate_url,
)

__all__ = [
    "ContentSecurityReport",
    "FetchResponse",
    "URLSecurityError",
    "ValidatedURL",
    "fetch_url_safely",
    "is_public_ip",
    "normalize_and_validate_url",
    "sanitize_untrusted_content",
    "wrap_untrusted_evidence",
]

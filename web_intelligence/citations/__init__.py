"""Validação de citações, associação determinística evidência→afirmação e fontes."""
from web_intelligence.citations.engine import (
    CitationEngineResult,
    ClaimLink,
    associate_and_cite,
)
from web_intelligence.citations.validator import (
    CitationValidationReport,
    ensure_sources_footer,
    format_sources_footer,
    validate_citations,
)

__all__ = [
    "CitationEngineResult",
    "CitationValidationReport",
    "ClaimLink",
    "associate_and_cite",
    "ensure_sources_footer",
    "format_sources_footer",
    "validate_citations",
]

"""Extração segura e leve de HTML para Markdown/texto (stdlib pura)."""
from web_intelligence.extraction.html import (
    ExtractedPage,
    ExtractionResult,
    PageFetcher,
    RobotsChecker,
    extract_html,
    fetch_and_extract,
)

__all__ = [
    "ExtractedPage",
    "ExtractionResult",
    "PageFetcher",
    "RobotsChecker",
    "extract_html",
    "fetch_and_extract",
]

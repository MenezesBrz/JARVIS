"""Avaliação explicável de fontes sem pontuações mágicas universais por domínio."""
from dataclasses import dataclass
from datetime import datetime, timezone
import re

from web_intelligence.models import SearchResult

_TOKEN_RE = re.compile(r"[a-zA-ZÀ-ÿ0-9_]{3,}")
_YEAR_RE = re.compile(r"\b(20\d{2})\b")

_PRIMARY_HINTS = (
    "docs.", "documentation", "developer.", "rfc-editor.org", "github.com",
    "python.org", "espressif.com", "ieee.org", "arxiv.org", "w3.org",
    "gov.br", ".gov", "nvd.nist.gov", "cve.org",
)
_ACADEMIC_HINTS = ("arxiv.org", "scholar.", "pubmed", "doi.org", ".edu", "acm.org", "ieee.org")
_NEWS_HINTS = ("news", "reuters", "apnews", "bbc.", "g1.", "folha.", "tecmundo", "canaltech", "theverge")


@dataclass(frozen=True)
class RankedSource:
    result: SearchResult
    source_category: str  # "official_docs" | "government" | "academic" | "news" | "general_web"
    is_primary: bool
    relevance_score: float
    freshness_score: float
    total_score: float
    reasons: tuple[str, ...]


def classify_source_category(domain: str, title: str = "", url: str = "") -> tuple[str, bool]:
    """Classifica a finalidade da fonte e se aparenta ser fonte primária."""
    d = (domain or "").lower()
    u = (url or "").lower()
    if d.endswith(".gov") or ".gov." in d or "nist.gov" in d:
        return "government", True
    if any(h in d for h in _ACADEMIC_HINTS):
        return "academic", True
    if any(h in d or h in u for h in ("docs.", "documentation", "developer.", "rfc-editor.org", "python.org", "espressif.com", "cve.org")):
        return "official_docs", True
    if "github.com" in d:
        return "official_docs", True
    if any(h in d for h in _NEWS_HINTS):
        return "news", False
    return "general_web", False


def _relevance(query: str, result: SearchResult) -> float:
    q_toks = {t.lower() for t in _TOKEN_RE.findall(query)}
    if not q_toks:
        return 0.0
    hay = f"{result.title} {result.snippet} {result.domain}".lower()
    r_toks = set(_TOKEN_RE.findall(hay))
    if not r_toks:
        return 0.0
    return round(len(q_toks & r_toks) / len(q_toks), 3)


def _freshness(published_at: str | None) -> tuple[float, str]:
    if not published_at:
        return 0.3, "sem data de publicação"
    m = _YEAR_RE.search(published_at)
    if not m:
        return 0.3, "data não estruturada"
    year = int(m.group(1))
    now_year = datetime.now(timezone.utc).year
    age = max(0, now_year - year)
    if age == 0:
        return 1.0, f"publicada em {year} (recente)"
    if age == 1:
        return 0.8, f"publicada em {year}"
    if age <= 3:
        return 0.55, f"publicada em {year}"
    return 0.25, f"publicada em {year} (antiga)"


class SourceEvaluator:
    """Rankeia fontes por relevância, status primário e frescor com justificativa."""

    def rank(self, query: str, results: list[SearchResult] | tuple[SearchResult, ...]) -> list[RankedSource]:
        ranked: list[RankedSource] = []
        for res in results:
            cat, is_primary = classify_source_category(res.domain, res.title, res.url)
            rel = _relevance(query, res)
            fresh, fresh_note = _freshness(res.published_at)
            primary_bonus = 0.25 if is_primary else 0.0
            total = round(rel * 0.55 + fresh * 0.20 + primary_bonus, 3)

            reasons = [f"categoria={cat}", f"relevância={rel:.2f}", fresh_note]
            if is_primary:
                reasons.append("fonte primária/oficial")
            ranked.append(
                RankedSource(
                    result=res,
                    source_category=cat,
                    is_primary=is_primary,
                    relevance_score=rel,
                    freshness_score=fresh,
                    total_score=total,
                    reasons=tuple(reasons),
                )
            )
        ranked.sort(key=lambda item: (item.total_score, item.is_primary, item.relevance_score), reverse=True)
        return ranked

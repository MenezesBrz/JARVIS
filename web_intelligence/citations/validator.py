"""Validação de integridade de citações `[n]` contra fontes realmente recuperadas."""
from dataclasses import dataclass
import re

from web_intelligence.verification.evidence import EvidenceItem

_CITATION_RE = re.compile(r"\[(\d{1,2})\]")


@dataclass(frozen=True)
class CitationValidationReport:
    cited_ids: tuple[int, ...]
    valid_ids: tuple[int, ...]
    broken_ids: tuple[int, ...]
    citation_precision: float
    citation_coverage: float
    status: str  # "valid" | "partial" | "missing" | "invalid"


def validate_citations(
    answer: str,
    sources: list[EvidenceItem] | tuple[EvidenceItem, ...],
) -> CitationValidationReport:
    """Separa precisão (citações válidas / emitidas) e cobertura (fontes citadas / disponíveis)."""
    available = {s.source_id for s in sources}
    raw_ids = sorted({int(m) for m in _CITATION_RE.findall(answer or "")})
    valid_ids = tuple(i for i in raw_ids if i in available)
    broken_ids = tuple(i for i in raw_ids if i not in available)

    if not available:
        return CitationValidationReport(
            cited_ids=tuple(raw_ids),
            valid_ids=(),
            broken_ids=tuple(raw_ids),
            citation_precision=1.0 if not raw_ids else 0.0,
            citation_coverage=0.0,
            status="valid" if not raw_ids else "invalid",
        )

    if not raw_ids:
        return CitationValidationReport(
            cited_ids=(),
            valid_ids=(),
            broken_ids=(),
            citation_precision=0.0,
            citation_coverage=0.0,
            status="missing",
        )

    precision = round(len(valid_ids) / len(raw_ids), 4)
    coverage = round(len(valid_ids) / len(available), 4)
    if broken_ids:
        status = "partial" if valid_ids else "invalid"
    else:
        status = "valid"

    return CitationValidationReport(
        cited_ids=tuple(raw_ids),
        valid_ids=valid_ids,
        broken_ids=broken_ids,
        citation_precision=precision,
        citation_coverage=coverage,
        status=status,
    )


def format_sources_footer(sources: list[EvidenceItem] | tuple[EvidenceItem, ...]) -> str:
    if not sources:
        return ""
    lines = ["", "Fontes:"]
    for src in sources:
        label = src.title or src.domain or src.url
        suffix = f" — {src.url}" if src.url else ""
        if src.published_at:
            suffix += f" ({src.published_at})"
        lines.append(f"[{src.source_id}] {label}{suffix}")
    return "\n".join(lines)


def ensure_sources_footer(
    answer: str,
    sources: list[EvidenceItem] | tuple[EvidenceItem, ...],
) -> tuple[str, CitationValidationReport]:
    """Garante que respostas com fontes recuperadas tenham seção `Fontes:` verificável."""
    report = validate_citations(answer, sources)
    if not sources:
        return answer, report
    if "fontes:" in (answer or "").lower():
        return answer, report
    return answer.rstrip() + "\n" + format_sources_footer(sources), report

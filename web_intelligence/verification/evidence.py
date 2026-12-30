"""Pacote de evidências com corroboração por domínios independentes e conflitos."""
from dataclasses import dataclass, field
import re

_VERSION_RE = re.compile(r"\b(?:v(?:ers[aã]o)?\s*)?(\d+\.\d+(?:\.\d+)?)\b", re.IGNORECASE)
_VOLT_RE = re.compile(r"\b(\d+(?:[.,]\d+)?)\s*v\b", re.IGNORECASE)


@dataclass(frozen=True)
class EvidenceItem:
    source_id: int
    title: str
    url: str
    domain: str
    content: str
    source_type: str  # "local" | "web"
    source_category: str = "general"
    is_primary: bool = False
    published_at: str | None = None
    retrieved_at: str = ""
    content_hash: str = ""
    risk_level: str = "low"


@dataclass(frozen=True)
class ConflictReport:
    topic: str
    values: tuple[str, ...]
    source_ids: tuple[int, ...]
    explanation: str


@dataclass(frozen=True)
class EvidencePackage:
    query: str
    items: tuple[EvidenceItem, ...] = ()
    independent_domains: tuple[str, ...] = ()
    corroborated: bool = False
    conflicts: tuple[ConflictReport, ...] = ()
    warnings: tuple[str, ...] = ()


def _detect_conflicts(items: list[EvidenceItem]) -> list[ConflictReport]:
    if len(items) < 2:
        return []
    conflicts: list[ConflictReport] = []

    # Detecta divergência de tensão elétrica (ex.: 3.3V vs 5V) entre fontes diferentes.
    volt_map: dict[str, set[int]] = {}
    for item in items:
        for m in _VOLT_RE.findall(item.content):
            norm = m.replace(",", ".")
            volt_map.setdefault(f"{norm}V", set()).add(item.source_id)
    if len(volt_map) > 1:
        # Só marca conflito se valores diferentes vierem de fontes distintas.
        distinct_pairs = [(v, ids) for v, ids in sorted(volt_map.items())]
        all_ids = sorted({sid for _, ids in distinct_pairs for sid in ids})
        if len(all_ids) > 1:
            conflicts.append(
                ConflictReport(
                    topic="voltage",
                    values=tuple(v for v, _ in distinct_pairs),
                    source_ids=tuple(all_ids),
                    explanation=f"Fontes citam tensões diferentes ({', '.join(v for v, _ in distinct_pairs)}).",
                )
            )

    # Detecta versões numéricas distintas citadas em fontes independentes.
    ver_map: dict[str, set[int]] = {}
    for item in items:
        for m in _VERSION_RE.findall(item.content):
            if m.startswith(("0.", "1.", "2.", "3.", "4.", "5.")):
                ver_map.setdefault(m, set()).add(item.source_id)
    if len(ver_map) > 1 and all(len(ids) == 1 for ids in ver_map.values()):
        vals = tuple(sorted(ver_map.keys())[:4])
        all_ids = tuple(sorted({sid for ids in ver_map.values() for sid in ids}))
        if len(all_ids) > 1:
            conflicts.append(
                ConflictReport(
                    topic="version",
                    values=vals,
                    source_ids=all_ids,
                    explanation=f"Fontes citam versões distintas ({', '.join(vals)}).",
                )
            )
    return conflicts


def build_evidence_package(query: str, items: list[EvidenceItem]) -> EvidencePackage:
    domains = tuple(sorted({item.domain for item in items if item.domain}))
    corroborated = len(domains) >= 2
    conflicts = tuple(_detect_conflicts(items))
    warnings: list[str] = []
    if len(items) == 1:
        warnings.append("Evidência baseada em apenas 1 fonte (não corroborada independentemente).")
    if conflicts:
        warnings.append(f"{len(conflicts)} possível(is) divergência(s) detectada(s) entre fontes.")
    return EvidencePackage(
        query=query,
        items=tuple(items),
        independent_domains=domains,
        corroborated=corroborated,
        conflicts=conflicts,
        warnings=tuple(warnings),
    )

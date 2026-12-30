"""Citation Engine 3.2 — associação determinística evidência → afirmação.

Não fabrica citações: só insere `[n]` quando a sentença possui sobreposição lexical
relevante com o texto real da fonte `n`. Sentenças sem suporte suficiente são
reportadas explicitamente como `unsupported_claims`.
"""
from dataclasses import dataclass
import re
import unicodedata

from web_intelligence.citations.validator import CitationValidationReport, format_sources_footer, validate_citations
from web_intelligence.verification.evidence import EvidenceItem

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-ZÀ-Ý0-9\"'])")
_WORD_RE = re.compile(r"[a-z0-9_]{3,}")
_EXISTING_CIT_RE = re.compile(r"\[\d{1,2}\]")
_STOPWORDS = frozenset({
    "que", "para", "com", "uma", "uns", "umas", "por", "dos", "das", "nos", "nas",
    "como", "mais", "mas", "foi", "sao", "ser", "tem", "ter", "seu", "sua", "seus",
    "suas", "esse", "essa", "isso", "este", "esta", "isto", "pelo", "pela", "sobre",
    "entre", "quando", "onde", "qual", "quais", "tambem", "apenas", "pode", "podem",
    "nao", "sim", "muito", "bem", "sem", "ate", "the", "and", "for", "with", "that",
    "this", "from", "are", "was", "were", "have", "has", "not", "you", "your",
})
_REFUSAL_HINTS = (
    "nao sei", "nao tenho acesso", "nao ha informacao", "evidencia insuficiente",
    "nao encontrei", "desculpe", "infelizmente", "cannot verify", "insufficient evidence",
)


def _norm_tokens(text: str) -> set[str]:
    low = unicodedata.normalize("NFKD", (text or "").lower())
    ascii_text = "".join(c for c in low if not unicodedata.combining(c))
    return {t for t in _WORD_RE.findall(ascii_text) if t not in _STOPWORDS}


@dataclass(frozen=True)
class ClaimLink:
    claim: str
    source_ids: tuple[int, ...]
    overlap_tokens: tuple[str, ...]
    score: float
    supported: bool


@dataclass(frozen=True)
class CitationEngineResult:
    answer: str
    claims: tuple[ClaimLink, ...]
    unsupported_claims: tuple[str, ...]
    validation: CitationValidationReport


def associate_and_cite(
    answer: str,
    sources: list[EvidenceItem] | tuple[EvidenceItem, ...],
    *,
    min_overlap: int = 2,
    min_ratio: float = 0.22,
    max_sources_per_claim: int = 2,
    add_footer: bool = True,
) -> CitationEngineResult:
    """Associa afirmações às fontes recuperadas sem inventar referências."""
    clean_answer = (answer or "").strip()
    if not clean_answer or not sources:
        rep = validate_citations(clean_answer, sources)
        return CitationEngineResult(clean_answer, (), (), rep)

    # Separa eventual seção "Fontes:" já existente.
    body = clean_answer
    footer_idx = clean_answer.lower().find("\nfontes:")
    if footer_idx != -1:
        body = clean_answer[:footer_idx].rstrip()

    source_tokens: list[tuple[EvidenceItem, set[str]]] = [
        (src, _norm_tokens(f"{src.title} {src.content}")) for src in sources
    ]

    sentences = [s.strip() for s in _SENTENCE_SPLIT_RE.split(body) if s.strip()]
    new_sentences: list[str] = []
    claim_links: list[ClaimLink] = []
    unsupported: list[str] = []

    for sent in sentences:
        # Não cita perguntas nem recusas explícitas.
        if sent.endswith("?"):
            new_sentences.append(sent)
            continue
        low_ascii = "".join(
            c for c in unicodedata.normalize("NFKD", sent.lower()) if not unicodedata.combining(c)
        )
        if any(h in low_ascii for h in _REFUSAL_HINTS):
            new_sentences.append(sent)
            continue

        s_toks = _norm_tokens(sent)
        if len(s_toks) < min_overlap:
            new_sentences.append(sent)
            continue

        matches: list[tuple[float, int, tuple[str, ...]]] = []
        for src, src_toks in source_tokens:
            overlap = sorted(s_toks & src_toks)
            if not overlap:
                continue
            ratio = len(overlap) / max(len(s_toks), 1)
            if len(overlap) >= min_overlap or ratio >= min_ratio:
                score = round(ratio * 0.7 + (len(overlap) / 10.0) * 0.3, 4)
                matches.append((score, src.source_id, tuple(overlap)))

        matches.sort(key=lambda item: (item[0], -item[1]), reverse=True)
        chosen = matches[:max_sources_per_claim]
        if chosen:
            chosen_ids = tuple(cid for _, cid, _ in chosen)
            best_score = chosen[0][0]
            best_overlap = chosen[0][2]
            claim_links.append(ClaimLink(sent, chosen_ids, best_overlap, best_score, True))
            if not _EXISTING_CIT_RE.search(sent):
                tag = " ".join(f"[{cid}]" for cid in chosen_ids)
                if sent[-1] in ".!":
                    sent = f"{sent[:-1]} {tag}{sent[-1]}"
                else:
                    sent = f"{sent} {tag}"
        else:
            claim_links.append(ClaimLink(sent, (), (), 0.0, False))
            unsupported.append(sent)

        new_sentences.append(sent)

    updated_body = " ".join(new_sentences) if len(new_sentences) > 1 else (new_sentences[0] if new_sentences else body)
    # Preserva quebras de linha quando havia múltiplas linhas e nenhuma nova citação alterou estrutura.
    if "\n" in body and len(sentences) == 1:
        updated_body = new_sentences[0]

    final_answer = updated_body
    if add_footer and "fontes:" not in final_answer.lower():
        final_answer = final_answer.rstrip() + "\n" + format_sources_footer(sources)

    validation = validate_citations(updated_body, sources)
    return CitationEngineResult(
        answer=final_answer,
        claims=tuple(claim_links),
        unsupported_claims=tuple(unsupported),
        validation=validation,
    )

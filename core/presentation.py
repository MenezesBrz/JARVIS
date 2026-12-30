"""Adaptive Presentation Engine — decide a estrutura ideal por intenção."""
from dataclasses import dataclass
import re

VALID_PRESENTATION_TYPES = frozenset({
    "conversational",
    "explanatory",
    "instructional",
    "technical",
    "comparative",
    "analytical",
    "procedural",
    "research",
    "troubleshooting",
    "summary",
    "code",
})

_GREETING_RE = re.compile(
    r"^\s*(?:oi|ol[aá]|bom\s+dia|boa\s+tarde|boa\s+noite|e\s+a[ií]|hello|hi|hey|tudo\s+bem)\b[.!?\s]*$",
    re.IGNORECASE,
)
_COMPARE_HINTS = ("compare", "comparar", "diferença entre", "diferenca entre", " vs ", "versus", "melhor entre", "vantagens e desvantagens")
_TROUBLESHOOT_HINTS = ("não conecta", "nao conecta", "não funciona", "nao funciona", "erro", "falha", "travou", "problema", "bug", "debug", "troubleshooting", "not working", "not connecting")
_CODE_HINTS = ("código", "codigo", "script", "função python", "funcao python", "implemente", "programa em", "write a python", "code example", "exemplo em python")
_PROCEDURAL_HINTS = ("como instalar", "passo a passo", "step by step", "tutorial", "como configurar", "como fazer", "guia para")
_SUMMARY_HINTS = ("resuma", "resumo", "summarize", "tl;dr", "em poucas palavras", "pontos principais")
_LIST_HINTS = ("ideias", "lista", "liste", "sugestões", "sugestoes", "dicas", "projetos", "exemplos", "5 ", "cinco ", "três ", "3 ", "10 ")
_TECH_HINTS = ("arquitetura", "protocolo", "comunicação", "comunicacao", "pipeline", "firmware", "api", "sqlite", "fts5", "ssrf", "tls", "hmac", "esp32")
_RESEARCH_HINTS = ("pesquise", "fontes", "evidência", "evidencia", "segundo", "atual", "versão", "versao", "cve-")
_ANALYTICAL_HINTS = ("analise", "análise", "avalie", "por que", "porque", "impacto", "riscos", "trade-off")


@dataclass(frozen=True)
class PresentationPlan:
    kind: str
    use_headings: bool
    use_table: bool
    use_numbered_list: bool
    use_bullets: bool
    use_code_block: bool
    concise: bool
    prompt_hint: str


def classify_presentation(query: str) -> PresentationPlan:
    """Classifica o tipo de apresentação adequado sem forçar templates desnecessários."""
    q = (query or "").strip()
    low = q.lower()

    if not q or _GREETING_RE.match(q):
        return PresentationPlan(
            "conversational", False, False, False, False, False, True,
            "Saudação simples: responda em 1–2 frases naturais, SEM títulos, SEM listas.",
        )
    if any(h in low for h in _COMPARE_HINTS):
        return PresentationPlan(
            "comparative", True, True, False, True, False, False,
            "Comparação: use uma tabela Markdown objetiva seguida dos principais trade-offs.",
        )
    if any(h in low for h in _CODE_HINTS):
        return PresentationPlan(
            "code", False, False, False, False, True, False,
            "Código: breve explicação seguida de bloco de código Markdown com a linguagem (ex.: ```python).",
        )
    if any(h in low for h in _TROUBLESHOOT_HINTS):
        return PresentationPlan(
            "troubleshooting", True, False, True, True, False, False,
            "Diagnóstico: use lista numerada com causas prováveis, o que inspecionar, sequência segura e resultado esperado.",
        )
    if any(h in low for h in _PROCEDURAL_HINTS):
        return PresentationPlan(
            "procedural", True, False, True, False, True, False,
            "Passo a passo: use lista numerada clara e blocos de código para comandos.",
        )
    if any(h in low for h in _SUMMARY_HINTS):
        return PresentationPlan(
            "summary", False, False, False, True, False, True,
            "Resumo: seja conciso e organize os pontos principais em tópicos curtos.",
        )
    if any(h in low for h in _RESEARCH_HINTS):
        return PresentationPlan(
            "research", True, False, False, True, False, False,
            "Pesquisa baseada em evidências: separe fatos confirmados de limitações e cite fontes apenas quando sustentarem a frase.",
        )
    if any(h in low for h in _LIST_HINTS):
        return PresentationPlan(
            "instructional", False, False, True, True, False, False,
            "Sugestões múltiplas: introdução curta seguida de itens separados com nome em negrito e explicação objetiva.",
        )
    if any(h in low for h in _ANALYTICAL_HINTS):
        return PresentationPlan(
            "analytical", True, False, False, True, False, False,
            "Análise: divida em parágrafos curtos com conclusão clara em negrito e pontos-chave.",
        )
    if any(h in low for h in _TECH_HINTS) and len(q.split()) >= 5:
        return PresentationPlan(
            "technical", True, False, False, True, True, False,
            "Explicação técnica: use subtítulos curtos, parágrafos legíveis, `código inline` para identificadores e tópicos quando útil.",
        )
    if len(q.split()) <= 6:
        return PresentationPlan(
            "conversational", False, False, False, False, False, True,
            "Pergunta direta e curta: responda de forma natural em 1–3 frases, sem excesso de títulos ou listas.",
        )
    return PresentationPlan(
        "explanatory", False, False, False, True, False, False,
        "Explicação clara: use parágrafos curtos, negrito apenas para termos-chave e listas só se ajudarem a leitura.",
    )

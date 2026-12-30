# Phase II — Factual Accuracy Engine (J.A.R.V.I.S. 3.3)

**Data:** 28/12/2026 | **Estado:** **`IMPLEMENTED & TESTED`**

- `web_intelligence/citations/engine.py` (`associate_and_cite()`) separa afirmações suportadas de `unsupported_claims`, nunca fabrica `[n]`, ignora perguntas e recusas explícitas e anexa `Fontes:` apenas com fontes efetivamente recuperadas.
- `core/knowledge.py` distingue documentos canônicos de meta-relatórios (`0.55×`) e bloqueia contaminação por único termo genérico (`len(q_tokens) >= 3 and len(overlap) < 2`).
- `core/assistant.py` expõe `last_context_breakdown` (rota, itens/chars de memória, conhecimento e histórico) e `last_citation_report` (`status`, `precision`, `coverage`, `valid_ids`, `broken_ids`, `unsupported_claims`).

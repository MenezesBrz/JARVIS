# Phase 7 — Citation & Evidence Quality Audit (J.A.R.V.I.S. 3.1)

**Data:** 28/12/2026  
**Estado:** **`VERIFIED STRUCTURALLY — REAL LLM END-TO-END MEASURED IN BENCHMARK 3.1`**

## Métricas auditadas (`web_intelligence/citations/validator.py`)
- **`citation_precision`:** fração de `[n]` emitidos pelo modelo que realmente existem no conjunto de fontes recuperadas (`valid_ids / cited_ids`).
- **`citation_coverage`:** fração das fontes recuperadas que foram efetivamente citadas (`valid_ids / len(sources)`).
- **`broken_ids`:** identificadores `[n]` inventados/inexistentes — sempre sinalizados (`status = "partial"` ou `"invalid"`).
- **`ensure_sources_footer()`:** garante que respostas com evidências recuperadas exibam o rodapé `Fontes:` com título, URL/arquivo e data de publicação (quando disponível).

## Distinção crítica (honestidade técnica)
- **Validade sintática ≠ suporte factual garantido:** um `[1]` válido confirma que a fonte `1` foi realmente recuperada, mas **não** substitui verificação semântica de que a frase inteira é sustentada pelo trecho `1`.
- **Detecção de conflitos (`verification/evidence.py`):** sinaliza divergências de tensão elétrica (ex.: `3.3V` vs `5V`) e versões distintas entre fontes independentes.
- **Corroboração independente:** exige ao menos 2 domínios distintos (`corroborated = len(independent_domains) >= 2`); fonte única gera aviso explícito.

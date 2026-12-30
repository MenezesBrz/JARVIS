# Phase III — Knowledge Retrieval Improvement (J.A.R.V.I.S. 3.3)

**Data:** 28/12/2026 | **Estado:** **`VALIDATED`**

- **Correção da contaminação RAG:** em [core/knowledge.py](file:///c:/Users/Pichau/Desktop/JARVIS/core/knowledge.py), consultas com 3+ tokens exigem **ao menos 2 termos em comum** (ou correspondência direta com título de seção ≥ 4 chars).
- **Penalização reforçada de meta-relatórios:** `AUDITORIA_*`, `PROGRESSO_*`, `RELATORIO_FINAL_*`, `BENCHMARK.md`, `CHANGELOG.md` recebem fator `0.55×`.
- **Saudações curtas sem RAG:** `Assistant.ask()` não injeta conhecimento técnico em `conversational` com ≤ 3 palavras.
- **Testes (`tests/test_jarvis_3_3.py`):** `"Quem é Max Verstappen?"` e `"Give me five ideas for hobbies"` retornam `[]` (zero contaminação por pinout).

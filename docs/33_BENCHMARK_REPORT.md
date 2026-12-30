# Phase VII — Benchmark & Validation Report (J.A.R.V.I.S. 3.3)

**Data:** 28/12/2026  
**Estado:** **`VALIDATED (REGRESSION + TARGETED CATCH)`**

## Achado real corrigido em execução (`TC1_max_verstappen`)
- Na execução real com `qwen2.5:3b`, o documento recém-criado `docs/33_KNOWLEDGE_RETRIEVAL.md` (que mencionava literalmente `"Quem é Max Verstappen?"` como exemplo) foi recuperado pelo BM25 e citado em `TC1_max_verstappen`.
- **Correção definitiva aplicada em [core/knowledge.py](file:///c:/Users/Pichau/Desktop/JARVIS/core/knowledge.py):** meta-relatórios de fase/auditoria (`AUDITORIA_`, `PROGRESSO_`, `RELATORIO_FINAL_`, `31_`, `32_`, `33_`, `BENCHMARK.md`, `CHANGELOG.md`) agora são **excluídos** da recuperação RAG para perguntas reais.
- **Revalidação imediata:** `kb.search_hits("Quem é Max Verstappen?")` retornou **`[]`** (zero contaminação).

## Resultados de regressão
- **`.venv` (`Python 3.15.0` + `MinGW-w64 g++ 16.2.0`):** **`258 passed, 1 skipped in 22.81s`** *(inclui 5/5 testes C++ de host)*.
- **`.venv-desktop` (`Python 3.13.17`):** **`50 passed in 3.37s`** *(inclui `test_jarvis_3_3.py`, `test_citation_engine_32.py` e `test_desktop.py`)*.
- **Revalidação pós-ajuste de meta-relatórios:** `test_jarvis_3_3.py` → **`4 passed in 0.37s`**.
- **Build `dist_3_3/`:** `exit 0` (`1m13s`), `SMOKE_RUNNING_AFTER_3S=True`, `100.189.327` bytes (~95,5 MB).

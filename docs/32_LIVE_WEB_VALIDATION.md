# Phase II — Live Web Validation (J.A.R.V.I.S. 3.2)

**Data:** 28/12/2026  
**Estado:** **`BLOCKED`** (aguardando instância SearXNG ativa; nenhum mock foi apresentado como busca real).

- **Validado com mocks determinísticos:** `tests/test_web_search.py` (normalização, deduplicação, filtros `language`/`freshness`, URLs inseguras, timeout, HTTP 503, JSON inválido, modo offline).
- **Não validado (bloqueado):** buscas reais em português/inglês contra SearXNG online e extração real de sites públicos externos no sandbox.

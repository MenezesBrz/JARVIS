# Phase VIII — Hybrid Intelligence Validation (J.A.R.V.I.S. 3.2)

**Data:** 28/12/2026  
**Estado:** **`VALIDATED (OFFLINE / DETERMINISTIC / LOCAL RAG)` — `BLOCKED (LIVE WEB)`**

- Roteador `classify_route()` (`deterministic` / `local_rag` / `live_web` / `hybrid` / `insufficient`) testado em `tests/test_web_evidence_citations.py` e no `dataset_v3.json`.
- Quando `JARVIS_WEB_ENABLED=false` ou sem SearXNG, o assistente **nunca** afirma ter pesquisado na internet.
- Dados pessoais e memórias privadas não são enviados para buscas externas.

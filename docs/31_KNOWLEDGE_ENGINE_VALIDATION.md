# Phase 6 — Knowledge Engine 3.1 Validation (J.A.R.V.I.S. 3.1)

**Data:** 28/12/2026  
**Estado:** **`SOFTWARE VERIFIED`**

## Verificações
- **SQLite `3.53.4` com FTS5 ativo (`unicode61 remove_diacritics 2`)** confirmado por execução.
- **Indexação incremental (SHA-256):** `added`, `updated`, `unchanged`, `removed`, `duplicate`, `error` (preservando versão válida anterior em falhas de leitura/tamanho).
- **Penalização de meta-relatórios (`0.65×`):** `AUDITORIA_*`, `PROGRESSO_*`, `RELATORIO_FINAL_*`, `BENCHMARK.md`, `CHANGELOG.md` têm menor prioridade frente à documentação canônica.
- **Separação entre cache temporário e base persistente:**
  - `ResearchCache` (TTL em SQLite separado) expira automaticamente e contabiliza `hits`/`misses`.
  - `KnowledgeEngine.ingest_web_document()` recusa ingestão sem `approved_by_user=True` (`PermissionError`).
  - Categoria `personal` exige `allow_personal=True`.
- **Integridade de dados:** base de usuário `%LOCALAPPDATA%\JARVIS\jarvis.db` e `data/` (`.gitkeep`) preservadas intactas; nenhuma migração destrutiva executada.

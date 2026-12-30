# Phase 11 — Reliability & Failure Recovery Report (J.A.R.V.I.S. 3.1)

**Data:** 28/12/2026  
**Estado:** **`VERIFIED`**

## Cenários de falha testados
| Cenário | Tipo de teste | Comportamento verificado |
|---|---|---|
| Ollama inacessível (`127.0.0.1:11439`) | **Real** | `AIError` limpo, sem travamento |
| Modelo inexistente (`modelo-inexistente-31:latest`) | **Real** | `AIError` orientativo (`ollama pull ...`) |
| Recuperação após falhas no mesmo provider | **Real** | `RECOVERY_OK=True` |
| Cancelamento durante streaming | **Real** | `AICancelledError` em `0,539s` |
| SearXNG indisponível (`127.0.0.1:8080`) | **Real** | `URLError` capturado sem derrubar o Core |
| HTTP 503 / timeout / JSON inválido / formato inválido | Mock determinístico | `SearchResponse(status="error")` |
| HTML malformado / encoding Latin-1 | Mock determinístico | Extração limpa sem exceção |
| Resposta acima de `max_bytes` | Mock determinístico | `URLSecurityError` imediato |
| Arquivo corrompido / vazio / > 2 MB no Knowledge Engine | Unitário | Versão válida anterior preservada (`status='error'`) |
| Ausência de retries infinitos | Inspeção + testes | Sem loops infinitos de retry em `SearXNGProvider` nem `ResearchOrchestrator` |

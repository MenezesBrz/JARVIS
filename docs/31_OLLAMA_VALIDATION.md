# Phase 1 — Ollama Real-World Validation (J.A.R.V.I.S. 3.1)

**Data:** 28/12/2026  
**Estado:** **`APPROVED (LOCAL REAL RUNTIME VERIFIED)`**

## Ambiente testado
- **Endpoint:** `http://127.0.0.1:11434/api/chat` (Ollama **`v0.40.26`**)
- **Modelo padrão:** `qwen2.5:3b` (`1.8 GB`, `installed=True`, `latency_ms=35.0`)
- **Modelos instalados:** `qwen3:0.6b (0.49GB)`, `qwen3.5:2b (2.5GB)`, `qwen2.5:3b (1.8GB)`, `llama3.2:1b (1.23GB)`

## Resultados reais executados
| Teste | Resultado | Métricas / Evidência |
|---|---|---|
| Conectividade e `/api/tags` | **PASS** | `READY=True`, `35.0 ms` |
| Inferência 1 (cold start) | **PASS** | `16,182s` (`load=14,451s`, `eval=1,293s`, `10` tokens, **`7,73 tok/s`**) — resposta correta (`Brasília é a capital do Brasil.`) |
| Inferência 2 (warm + streaming) | **PASS** | `1,218s` (**`TTFT=0,275s`**, `load=0,008s`, `8` tokens, **`8,46 tok/s`**, `7` chunks) — resposta correta (`2 + 2 = 4`) |
| Cancelamento cooperativo | **PASS** | `CANCELLED_OK` em **`0,539s`** |
| Modelo inexistente | **PASS** | `AIError` limpo (`Modelo 'modelo-inexistente-31:latest' não encontrado...`) |
| Servidor inacessível (`:11439`) | **PASS** | `AIError` limpo (`Não foi possível conectar ao Ollama...`) |
| Recuperação pós-falhas | **PASS** | `RECOVERY_OK=True`, `REPLY=OK`, `HISTORY_SAMPLES=3` |

Nenhum modelo foi baixado ou alterado automaticamente.

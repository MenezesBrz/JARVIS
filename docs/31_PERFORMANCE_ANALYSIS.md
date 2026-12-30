# Phase 9 — Performance & Resource Analysis (J.A.R.V.I.S. 3.1)

**Data:** 28/12/2026  
**Hardware de referência:** AMD Ryzen 5 5600GT (6C/12T), ~7,4 GB RAM, vídeo integrado AMD Radeon (CIM bloqueado pelo sandbox nesta sessão).

## Medições reais coletadas
- **Ollama `/api/version`:** `0,008s` | **`/api/tags`:** `0,044s`
- **Cold start `qwen2.5:3b`:** `16,182s` (`load_duration_s=14,451s`, `7,73 tok/s`)
- **Warm streaming `qwen2.5:3b`:** `1,218s` (**`TTFT=0,275s`**, `8,46 tok/s`)
- **Cancelamento cooperativo:** `0,539s`
- **Testes web/segurança (`41` testes stdlib):** `0,32s`
- **Overhead de dependências da 3.0/3.1:** **0 pacotes externos adicionados**, impacto mínimo no executável (`dist_3_0` ~95,5 MB vs `dist_2_2` ~95,4 MB).

## Gargalo principal e recomendação
- O gargalo dominante é a **inferência CPU do Ollama (~7,7–8,5 tok/s)** e o **cold start (~14,5s)** quando o modelo é descarregado.
- Manter `JARVIS_OLLAMA_KEEP_ALIVE=5m` evita recarregamentos repetidos; `ResearchCache` (SQLite TTL) evita buscas web redundantes.

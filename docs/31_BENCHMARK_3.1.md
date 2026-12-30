# Phase 8 — Real Benchmark 3.1 (J.A.R.V.I.S. 3.1)

**Data:** 28/12/2026  
**Arquivo bruto:** `benchmarks/results/aria_v31_real_20261228_185917.json` / `.csv`  
**Modelo real:** `qwen2.5:3b` (Ollama `v0.40.26`, `num_predict=64`)  
**Amostra:** estratificada (`4 dev` + `4 validation` = `8` perguntas de `dataset_v3.json`, sem usar `validation` para ajuste).

## Resultados reais vs 3.0 determinístico

| Modo | Estado | Perguntas | Mediana (s) | p95 (s) | tok/s | Erro | Citações inline válidas | Quebradas |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `A_no_rag_real` | **`EXECUTED (REAL)`** | `8` (`4d/4v`) | **`9,987s`** | `10,348s` | `6,63` | `0,0%` | `n/a` | `0` |
| `B_local_rag_real` | **`EXECUTED (REAL)`** | `8` (`4d/4v`) | **`10,846s`** | `14,781s` | `6,65` | `0,0%` | **`0,0%`** (`6/6 missing`) | `0` |
| `C_live_web_real` | **`BLOCKED_NO_SEARXNG`** | — | — | — | — | — | — | — |
| `D_hybrid_real` | **`BLOCKED_NO_SEARXNG`** | — | — | — | — | — | — | — |

## Comparação metodológica honesta com a 3.0
- No **Benchmark 3.0** (`runner_v3.py`), `citation_precision = 1.0` e `accuracy = 1.0` foram obtidos de forma **determinística** (o runner inseria `[1]` para validar o pipeline e usava mocks para web).
- No **Benchmark 3.1** (`runner_v31.py`), o modelo **`qwen2.5:3b` real** apresentou:
  - Estabilidade total (`0,0%` de erros e `0` citações inventadas/quebradas).
  - Latência previsível (`9,987s` sem RAG → `10,846s` com RAG, `+0,86s` de prefill).
  - **Achado real importante:** embora `ensure_sources_footer()` anexe determinísticamente o rodapé `Fontes:` com as fontes recuperadas, o modelo local `3B` ainda **não** emitiu marcadores inline `[1]` espontaneamente em `6/6` respostas (`cit=missing`) quando a pergunta era de conhecimento geral/Python. Isso comprova que melhorar *citation coverage* inline em modelos 3B exige pós-processamento ou instrução/exemplo *few-shot* curto — e nunca deve ser mascarado por benchmarks sintéticos.

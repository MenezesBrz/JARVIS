# Phase VII — Benchmark Report (J.A.R.V.I.S. 3.2)

**Data:** 28/12/2026  
**Arquivo bruto:** `benchmarks/results/aria_v31_real_20261228_194351.json` / `.csv`  
**Modelo real:** `qwen2.5:3b` (Ollama `v0.40.26`, `num_predict=64`, amostra estratificada `4 dev / 4 validation`)

## Comparação real 3.1 → 3.2 (`B_local_rag_real`)
| Métrica | 3.1 (sem Citation Engine) | 3.2 (com `associate_and_cite()`) | Delta |
|---|---:|---:|---:|
| **`citation_valid_rate`** | `0,0%` (`0/6`) | **`33,33%` (`2/6`)** | **`+33,33 p.p.`** |
| **`citation_precision_avg`** | `0,00` | **`0,3333`** | **`+0,3333`** |
| **`citation_coverage_avg`** | `0,00` | **`0,2222`** | **`+0,2222`** |
| **`broken_citations`** | `0` | **`0`** | estável |
| **`error_rate`** | `0,0%` | **`0,0%`** | estável |
| **Mediana (s)** | `10,846s` | `14,531s` *(build PyInstaller concorrente na CPU)* | `+3,685s` |
| **`tok/s`** | `6,65` | `5,35` *(CPU compartilhada)* | `-1,30` |

## Estados completos
- **`A_no_rag_real`:** `VALIDATED` (mediana `14,029s`, p95 `22,765s`, `5,0 tok/s`, `error_rate=0,0%`).
- **`B_local_rag_real`:** `VALIDATED` (`V3-01` e `V3-07` receberam citações verificadas; `V3-02/04/06/08` ficaram honestamente sem `[n]` porque os trechos locais recuperados não sustentavam aquelas frases gerais).
- **`C_live_web_real` / `D_hybrid_real`:** **`BLOCKED_NO_SEARXNG`** (sem mocks).

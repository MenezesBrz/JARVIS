# Relatório Final — J.A.R.V.I.S. 3.1 (Operational Validation & Real-World Intelligence)

**Data:** 28/12/2026  
**Branch / Commit base:** `main` @ `7550f85` (alterações locais preservadas; `51` linhas em `git status --short`; nenhum commit/push realizado)  
**Veredito final:** **`APPROVED WITH LIMITATIONS`**

*(Core local, Ollama `v0.40.26` real com `qwen2.5:3b`, streaming, cancelamento, recuperação de falhas, Knowledge Engine FTS5, segurança SSRF/IP pinning/prompt injection, suítes de regressão Python `3.15` e `3.13`, Benchmark 3.1 real A/B e build `dist_3_1/` com smoke test foram verificados. As integrações reais `C_live_web` / `D_hybrid` com SearXNG permanecem bloqueadas por ausência de instância local e Docker; hardware físico e `g++` host seguem pendentes.)*

---

## 1. Fases executadas e documentos gerados
- **Phase 0 — Pre-Flight Audit:** [31_PRE_FLIGHT_AUDIT.md](31_PRE_FLIGHT_AUDIT.md)
- **Phase 1 — Ollama Real-World Validation:** [31_OLLAMA_VALIDATION.md](31_OLLAMA_VALIDATION.md) (**REAL PASS**)
- **Phase 2 — SearXNG Integration:** [31_SEARXNG_VALIDATION.md](31_SEARXNG_VALIDATION.md) (**BLOCKED — sem instância/Docker**)
- **Phase 3 — Web Extraction & Security:** [31_WEB_SECURITY_VALIDATION.md](31_WEB_SECURITY_VALIDATION.md) (**mocks PASS; HTTP externo bloqueado no sandbox**)
- **Phases 4–5 — Pipeline & Hybrid Intelligence:** [31_HYBRID_INTELLIGENCE_VALIDATION.md](31_HYBRID_INTELLIGENCE_VALIDATION.md) (**PASS**)
- **Phase 6 — Knowledge Engine 3.1:** [31_KNOWLEDGE_ENGINE_VALIDATION.md](31_KNOWLEDGE_ENGINE_VALIDATION.md) (**PASS**)
- **Phase 7 — Citation & Evidence Quality:** [31_CITATION_QUALITY.md](31_CITATION_QUALITY.md) (**auditoria estrutural + medição real**)
- **Phase 8 — Real Benchmark 3.1:** [31_BENCHMARK_3.1.md](31_BENCHMARK_3.1.md) + `benchmarks/runner_v31.py` + `benchmarks/results/aria_v31_real_20261228_185917.{json,csv}`
- **Phase 9 — Performance & Resources:** [31_PERFORMANCE_ANALYSIS.md](31_PERFORMANCE_ANALYSIS.md)
- **Phase 10 — Command Center 3.1:** [31_DESKTOP_VALIDATION.md](31_DESKTOP_VALIDATION.md)
- **Phase 11 — Reliability & Recovery:** [31_RELIABILITY_REPORT.md](31_RELIABILITY_REPORT.md)
- **Phase 12 — Regression & Compatibility:** [31_REGRESSION_REPORT.md](31_REGRESSION_REPORT.md)
- **Phase 13 — Build & Distribution:** [31_BUILD_VALIDATION.md](31_BUILD_VALIDATION.md) (`dist_3_1/`)
- **Phase 14 — Operational Guide:** [GUIA_OPERACIONAL_3.1.md](GUIA_OPERACIONAL_3.1.md)

## 2. Resultados consolidados de testes e benchmark
- **`.venv` (`Python 3.15.0`):** **`245 passed, 6 skipped in 49.35s`** (`0` regressões; 5 C++ host sem `g++`, 1 Desktop isolado).
- **`.venv-desktop` (`Python 3.13.17`):** **`42 passed in 5.11s`** (`0` regressões).
- **`pip check`:** `No broken requirements found.`
- **Ollama real (`v0.40.26`, `qwen2.5:3b`):**
  - Cold start: `16,182s` (`7,73 tok/s`).
  - Warm streaming: `1,218s` (`TTFT=0,275s`, `8,46 tok/s`).
  - Cancelamento: `0,539s`.
  - Modelo inexistente / porta inacessível / recuperação: **todos PASS**.
- **Benchmark 3.1 real (`aria_v31_real_20261228_185917.json`, `4 dev / 4 val`):**
  - `A_no_rag_real`: mediana **`9,987s`**, p95 `10,348s`, `6,63 tok/s`, `error_rate=0,0%`, `broken_citations=0`.
  - `B_local_rag_real`: mediana **`10,846s`**, p95 `14,781s`, `6,65 tok/s`, `error_rate=0,0%`, `broken_citations=0`, **citações inline espontâneas = `0,0%` (`6/6 missing`)** — achado honesto documentado (o rodapé `Fontes:` continua anexado determinísticamente).
  - `C_live_web_real` / `D_hybrid_real`: **`BLOCKED_NO_SEARXNG`**.
- **Build `dist_3_1/`:** `exit 0` (`2m6s`), `.exe` `2.579.198` bytes, pacote total `100.146.599` bytes (~95,5 MB), smoke test `SMOKE_RUNNING_AFTER_3S=True`.
- **Preservação:** `dist/`, `dist_2_1_1/`, `dist_2_2/`, `dist_3_0/`, `data/` (apenas `.gitkeep`), `dataset_v1.json`, `dataset_v3.json`, `runner_v3.py`, backups pré-2.2 e pré-3.0 e `.env` real **100% preservados**.

## 3. Dependências externas e limitações pendentes
1. **SearXNG local / Docker:** indisponíveis nesta máquina (`WinError 10061` em `:8080`; `DOCKER_NOT_FOUND`).
2. **Citações inline em modelos 3B:** `qwen2.5:3b` não emitiu `[1]` espontaneamente em `6/6` perguntas gerais/Python no `B_local_rag_real`; melhorar *citation coverage* inline exigirá *few-shot* curto ou associação pós-geração.
3. **Hardware físico:** ESP32 DevKitC-32 (CH340C) e sensores ainda aguardando entrega.
4. **`g++` no Windows:** 5 testes C++ de host seguem `skipped`.
5. **Wi-Fi TCP / Mobile API local:** sem TLS embutido (loopback/LAN isolada/VPN apenas).

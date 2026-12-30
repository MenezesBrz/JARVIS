# Relatório Final — J.A.R.V.I.S. 3.2 (External Dependency Resolution)

**Data:** 28/12/2026  
**Branch / Commit base:** `main` @ `7550f85` (alterações locais preservadas; nenhum commit/push realizado)  
**Resumo:** **`3.2 CONCLUÍDO COM GRANDES DESBLOQUEIOS — RESTAM APENAS SEARXNG/DOCKER (SO) E HARDWARE FÍSICO`**

## 1. Bloqueios resolvidos na versão 3.2
1. **Compilador C++ instalado (`MinGW-w64 g++ 16.2.0` via `winget`):**
   - `BrechtSanders.WinLibs.POSIX.UCRT` `16.2.0-14.0.0-r3`.
   - **Todos os 5 testes C++ de host do firmware ESP32 passaram** (`tests/test_firmware_host.py`: **`5 passed in 5.61s`**, antes `5 skipped`).
2. **Citation Engine 3.2 determinístico (`web_intelligence/citations/engine.py`):**
   - Associação evidência → afirmação (`associate_and_cite()`) integrada ao `core/assistant.py` e ao `benchmarks/runner_v31.py`.
   - No benchmark real com `qwen2.5:3b`: **`citation_valid_rate` subiu de `0,0%` (`0/6`) → `33,33%` (`2/6`)** com **`0` citações quebradas/inventadas**.
3. **TLS 1.2+ opcional na Mobile API (`api/server.py`):**
   - Suporte a `tls_certfile`/`tls_keyfile` (`ssl.TLSVersion.TLSv1_2`), rejeição imediata de config parcial ou certificado inválido, bind em `127.0.0.1` preservado.
4. **Causa exata do `exit 1` da Phase 0 (3.1) identificada:**
   - `Get-CimInstance` disparando `CimException` dentro do sandbox.

## 2. Resultados consolidados de testes e benchmark
- **`.venv` (`Python 3.15.0`):** **`254 passed, 1 skipped in 23.87s`** *(antes: `245 passed, 6 skipped`; único skip restante é `test_desktop.py`, que roda em `.venv-desktop`).*
- **`tests/test_firmware_host.py` (C++ `g++ 16.2.0`):** **`5 passed in 5.61s`**.
- **`.venv-desktop` (`Python 3.13.17`):** **`46 passed in 2.64s`** *(inclui `test_citation_engine_32.py` e `test_desktop.py`).*
- **Benchmark real 3.2 (`aria_v31_real_20261228_194351.json`, `qwen2.5:3b`):**
  - `A_no_rag_real`: mediana `14,029s`, `5,0 tok/s`, `error_rate=0,0%` *(CPU compartilhada com build PyInstaller)*.
  - `B_local_rag_real`: mediana `14,531s`, `5,35 tok/s`, `error_rate=0,0%`, **`citation_valid_rate=33,33%` (`2/6`)**, `broken_citations=0`.
  - `C_live_web_real` / `D_hybrid_real`: **`BLOCKED_NO_SEARXNG`**.
- **Build `dist_3_2/`:** `exit 0` (`3m37s`), `.exe` **`2.584.995` bytes**, pacote total **`100.170.120` bytes (~95,5 MB)**, smoke test **`SMOKE_RUNNING_AFTER_3S=True`**; todos os builds anteriores (`dist/`, `dist_2_1_1/`, `dist_2_2/`, `dist_3_0/`, `dist_3_1/`) preservados.

## 3. O que permanece bloqueado / pendente
- **SearXNG / Docker / WSL2 (`BLOCKED`):** `docker` ausente e `wsl` sem distribuições instaladas; instalação de Docker Desktop ou `wsl --install -d Ubuntu` exige aprovação explícita do usuário por envolver configuração de SO.
- **Hardware físico (`PENDING HARDWARE`):** ESP32 DevKitC-32 (CH340C) e sensores aguardando entrega.
- **Wi-Fi TCP da ESP32:** permanece com `HMAC-SHA256` sem TLS embutido (uso restrito a LAN isolada/VPN).

## 4. Documentos gerados na 3.2
- [32_ENVIRONMENT_AUDIT.md](32_ENVIRONMENT_AUDIT.md)
- [32_SEARXNG_DEPLOYMENT.md](32_SEARXNG_DEPLOYMENT.md)
- [32_LIVE_WEB_VALIDATION.md](32_LIVE_WEB_VALIDATION.md)
- [32_CITATION_ENGINE.md](32_CITATION_ENGINE.md)
- [32_CPP_VALIDATION.md](32_CPP_VALIDATION.md)
- [32_COMMUNICATION_SECURITY.md](32_COMMUNICATION_SECURITY.md)
- [32_HARDWARE_READINESS.md](32_HARDWARE_READINESS.md)
- [32_BENCHMARK_REPORT.md](32_BENCHMARK_REPORT.md)
- [32_HYBRID_INTELLIGENCE.md](32_HYBRID_INTELLIGENCE.md)
- [32_SECURITY_AUDIT.md](32_SECURITY_AUDIT.md)
- [PROGRESSO_3.2.md](PROGRESSO_3.2.md)

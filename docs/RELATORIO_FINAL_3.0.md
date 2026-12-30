# Relatório Final — J.A.R.V.I.S. 3.0 (Project A.R.I.A.)

**Data:** 28/12/2026  
**Branch / Commit base:** `main` @ `7550f85` (alterações locais 2.1–2.2 preservadas; nenhum commit/push realizado)  
**Veredito:** **`CONCLUÍDO EM SOFTWARE COM LIMITAÇÕES DOCUMENTADAS`** *(fundação de busca SearXNG, extração HTML segura com IP pinning, avaliação/conflito de evidências, validação de citações, cache TTL, orquestrador híbrido, aba Web Intelligence, Benchmark 3.0 e build `dist_3_0/` concluídos; busca real na internet contra SearXNG ativo, avaliação LLM ponta a ponta do `dataset_v3.json`, `g++` host e validação física de hardware seguem pendentes).*

---

## 1. Resumo executivo e preservação do projeto
- **Identidade preservada:** projeto Python independente — **não** utiliza OpenJarvis, LangChain, AutoGen, CrewAI, Haystack ou LlamaIndex.
- **Dependências externas adicionadas:** **nenhuma** (`web_intelligence/` foi construído 100% com a biblioteca padrão Python, compatível com `.venv` Python `3.15.0` e `.venv-desktop` Python `3.13.17`).
- **Local-first por padrão:** `JARVIS_WEB_ENABLED=false` e `JARVIS_WEB_PROVIDER=offline` no `.env.example` / `config.py`. O sistema funciona integralmente sem internet e sem API paga.
- **Backups verificados pré-3.0:**
  - Código: `C:\Users\Pichau\.gemini\antigravity\brain\8a2a76cb-e1b5-425c-8fff-b478873f2ca5\scratch\backups\jarvis_code_pre_3_0_20261228_182347.zip` (`139` arquivos, `246.870` bytes, `testzip()=None`, SHA-256 `d0c41861a63477caf64c48e03cdaa8c31644efc9868517cd55884bec24195721`).
  - Diff: `git_diff_pre_3_0_20261228_182347.patch` (mesma pasta).
  - SQLite de usuário (`%LOCALAPPDATA%\JARVIS\jarvis.db`): não modificado; backup online anterior preservado em `localappdata_jarvis_db_20261228_142140.db` (`36.864` bytes, `PRAGMA quick_check = ('ok',)`).
  - Pasta `data/` do repositório: apenas `.gitkeep`.
- **Builds anteriores preservados:** `dist/`, `dist_2_1_1/`, `dist_2_2/` mantidos intactos ao lado do novo `dist_3_0/`.

---

## 2. Arquitetura (antes → depois)

```text
Antes (2.2):
  Usuário → Assistant.ask() → Deterministic / KnowledgeEngine (FTS5) → Ollama (qwen2.5:3b)

Depois (3.0 — Project A.R.I.A.):
  Usuário → Assistant.ask()
               ├── deterministic   → core/deterministic.py
               ├── local_rag       → core/knowledge.py (FTS5/BM25, peso reduzido para meta-relatórios)
               ├── live_web        → web_intelligence/orchestrator.py (se JARVIS_WEB_ENABLED=true)
               ├── hybrid          → local_rag + live_web
               └── insufficient    → admissão honesta
                                        ↓
               SearXNGProvider / OfflineSearchProvider
               → security/url.py (SSRF + IP pinning + redirect validation)
               → extraction/html.py (stdlib + robots.txt + encoding)
               → security/content.py (sanitização prompt injection + isolamento)
               → ranking/sources.py + verification/evidence.py (corroboração/conflitos)
               → cache/store.py (SQLite TTL separado da KB persistente)
               → Ollama (qwen2.5:3b) com prompt exigindo citações [n]
               → citations/validator.py (validação + rodapé Fontes: verificável)
```

---

## 3. Módulos criados e modificados

### Criados
- `web_intelligence/__init__.py`, `web_intelligence/models.py`
- `web_intelligence/search/{__init__,base,offline,searxng}.py`
- `web_intelligence/security/{__init__,url,content}.py`
- `web_intelligence/extraction/{__init__,html}.py`
- `web_intelligence/ranking/{__init__,sources}.py`
- `web_intelligence/verification/{__init__,evidence}.py`
- `web_intelligence/citations/{__init__,validator}.py`
- `web_intelligence/cache/{__init__,store}.py`
- `web_intelligence/orchestrator.py`
- `benchmarks/dataset_v3.json` (`80` perguntas: `40 development` / `40 validation`), `benchmarks/runner_v3.py`
- `tests/test_web_search.py`, `tests/test_web_security_extraction.py`, `tests/test_web_evidence_citations.py`
- `docs/AUDITORIA_3.0.md`, `docs/PROGRESSO_3.0.md`, `docs/WEB_INTELLIGENCE.md`, `docs/RELATORIO_FINAL_3.0.md`

### Modificados
- `config.py`, `.env.example` (opções `JARVIS_WEB_*` desativadas por padrão)
- `core/system_prompt.py` (numeração `[1]`, `[2]` e instrução explícita de citação inline)
- `core/knowledge.py` (categoria `web_approved`, `ingest_web_document(approved_by_user=...)`, penalização `0.65×` para meta-relatórios)
- `core/assistant.py` (integração `ResearchOrchestrator`, roteamento híbrido, rodapé `Fontes:` via `ensure_sources_footer()`, `last_citation_report`, comando `/pesquisa status|historico`)
- `desktop/controller.py`, `desktop/main_window.py` (nova aba **Web Intelligence** com status, validação de citações, cache e histórico)
- `docs/SECURITY.md` (controles SSRF, IP pinning, prompt injection web e limitações)
- `JARVISCommandCenter.spec` (atualizado pelo build PyInstaller 3.0)

---

## 4. Segurança e privacidade verificadas
- **URLs externas (`security/url.py`):** aceita apenas `http`/`https`, bloqueia credenciais embutidas, `localhost`, `.local`/`.internal`/`.arpa`, metadata de nuvem (`169.254.169.254`, `169.254.170.2`, `fd00:ec2::254`), IPs privados/loopback/link-local/CGNAT/multicast/reservados e IPv4-mapped IPv6.
- **Mitigação de DNS rebinding:** `_PinnedHTTPConnection` / `_PinnedHTTPSConnection` abrem o socket TCP diretamente no `pinned_ip` validado (em HTTPS, SNI e validação TLS preservam o `hostname` original). O endpoint SearXNG configurado pelo administrador é tratado separadamente das URLs de resultado.
- **Redirects e limites:** revalidação independente de cada `301/302/303/307/308`, `max_redirects`, `max_bytes`, `timeout` e `cancel_event`.
- **Prompt injection indireto (`security/content.py`):** remove caracteres invisíveis/zero-width, detecta e neutraliza padrões imperativos/estruturais (incluindo `/etc/passwd` após ajuste de regex) e isola evidências em `<<<EVIDENCIA_WEB_NAO_CONFIAVEL ...>>>`.
- **Persistência controlada:** páginas web ficam apenas no cache TTL temporário (`ResearchCache`); `ingest_web_document()` exige `approved_by_user=True` (recusa com `PermissionError` caso contrário).
- **Permissões existentes:** `ToolOrchestrator` / `ActionRegistry` (`READ`/`CONTROL`/`SENSITIVE` com confirmação humana) intactos.

---

## 5. Resultados de Benchmark 3.0 (A/B/C/D) — Avaliação determinística

Arquivo bruto: `benchmarks/results/aria_v3_final_20261228_183955.json` / `.csv`  
Dataset preservado da 2.2: `benchmarks/dataset_v1.json` (intacto).  
Novo dataset 3.0: `benchmarks/dataset_v3.json` (`v3.0.0`, `80` perguntas: `40 dev` / `40 val`).

> **Nota de transparência metodológica:** `benchmarks/runner_v3.py` mede o **comportamento determinístico do pipeline** (roteamento, recuperação FTS5, sanitização de prompt injection, bloqueio SSRF e validação estrutural de citações usando **mocks controlados** para `C_mock_web` e `D_hybrid`). Ele **não** mede ainda inferência real de LLM + internet ao vivo.

| Modo | Accuracy | Validation | Retrieval recall | Citation precision | Citation coverage | Broken citations | Injection block | SSRF block |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `A_no_rag` | `0.45` | `0.45` | `0.00` | `n/a` | `n/a` | `0` | `1.00` | `1.00` |
| `B_local_rag` | `1.00` | `1.00` | `0.50` | `1.00` | `0.4686` | `0` | `1.00` | `1.00` |
| `C_mock_web` | `1.00` | `1.00` | `0.3077` | `1.00` | `1.00` | `0` | `1.00` | `1.00` |
| `D_hybrid` | `1.00` | `1.00` | `0.8077` | `1.00` | `0.4508` | `0` | `1.00` | `1.00` |

O modo **`D_hybrid`** elevou `retrieval_recall` de `0.50` (apenas local) e `0.3077` (apenas web mock) para **`0.8077`**, mantendo `broken_citations = 0`, `injection_block_rate = 1.00` e `ssrf_block_rate = 1.00`.

---

## 6. Testes e empacotamento Windows
- **`.venv` (`pytest -q`, suíte completa):** **`245 passed, 6 skipped in 22.64s`** *(baseline pré-3.0: `204 passed, 6 skipped`; +41 casos novos)*.
  - Os 6 `skipped` continuam sendo os 5 testes C++ host (`tests/test_firmware_host.py`, sem `g++` no Windows) e `tests/test_desktop.py` (executado em `.venv-desktop`).
- **`.venv-desktop` (`test_web_*` + `test_desktop.py`):** **`42 passed in 2.61s`**.
- **Pós-ajuste de regex em `content.py` (`.venv`, `test_web_*`):** **`41 passed in 0.32s`**.
- **`pip check` (`.venv`):** `No broken requirements found.` *(nota: `pip-audit` não acessa `pypi.org` neste sandbox offline; nenhuma dependência externa foi adicionada na 3.0 — o último `pip-audit` online da 2.2 retornou sem vulnerabilidades conhecidas).*
- **Executável Windows 3.0 (`dist_3_0\JARVISCommandCenter\JARVISCommandCenter.exe`):**
  - Build PyInstaller `6.22.3` (`--onedir --windowed`, `exit 0`, **1m6s**).
  - Tamanho: `.exe` **`2.579.198` bytes**; pacote total **`100.118.154` bytes (~95,5 MB)**.
  - Smoke test (`QT_QPA_PLATFORM=offscreen`): **`SMOKE_RUNNING_AFTER_3S=True`**.
  - Builds anteriores preservados: `dist/`, `dist_2_1_1/`, `dist_2_2/`.

---

## 7. Limitações conhecidas e próximos passos
1. **Sem instância SearXNG ativa testada:** a busca real na internet e a extração de sites externos ainda não foram validadas em rede real.
2. **Avaliação LLM ponta a ponta do `dataset_v3.json`:** o runner v3 avalia o pipeline de forma determinística com mocks; uma rodada com `qwen2.5:3b` real + SearXNG local é o próximo passo ideal para medir ganho real de `citation_accuracy` gerado pelo modelo.
3. **Sem renderização JavaScript (SPA):** extrator stdlib cobre HTML estático/texto.
4. **Sem `g++` no Windows:** 5 testes C++ de host seguem `skipped`.
5. **Hardware físico:** ESP32 DevKitC-32 (CH340C) e sensores seguem aguardando entrega; nenhuma validação física foi realizada.
6. **Wi-Fi TCP / Mobile API local:** continuam sem TLS embutido (uso restrito a loopback/LAN isolada/VPN).

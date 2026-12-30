# Auditoria Técnica e Arquitetura — J.A.R.V.I.S. 3.0 (Project A.R.I.A.)

**Data:** 28/12/2026  
**Branch / Commit base:** `main` @ `7550f85` (alterações locais 2.1 / 2.1.1 / 2.2 preservadas; nenhum commit/push realizado)  
**Escopo desta etapa:** **Fase 1 — Auditoria e Design** (nenhuma mudança arquitetural ou de código realizada ainda).

---

## 1. Estado inicial e backups verificados

- **Alterações locais preservadas:** 16 arquivos rastreados modificados + módulos novos não rastreados (`api/`, `benchmarks/`, `core/deterministic.py`, `core/knowledge.py`, testes e docs 2.1–2.2).
- **Backup de código pré-3.0:** `C:\Users\Pichau\.gemini\antigravity\brain\8a2a76cb-e1b5-425c-8fff-b478873f2ca5\scratch\backups\jarvis_code_pre_3_0_20261228_182347.zip`
  - **Arquivos:** `139` | **Tamanho:** `246.870` bytes | **`testzip()`:** `None` (íntegro)
  - **SHA-256:** `d0c41861a63477caf64c48e03cdaa8c31644efc9868517cd55884bec24195721`
- **Backup do diff:** `git_diff_pre_3_0_20261228_182347.patch` (mesma pasta).
- **Banco SQLite de usuário (`%LOCALAPPDATA%\JARVIS\jarvis.db`):** acesso bloqueado fora do workspace pelo sandbox nesta sessão (`sqlite3.OperationalError: unable to open database file`). O backup online íntegro realizado antes da 2.2 permanece preservado em `scratch\backups\localappdata_jarvis_db_20261228_142140.db` (`36.864` bytes, `PRAGMA quick_check = ('ok',)`). A pasta `data\` do repositório contém apenas `.gitkeep`.
- **Baseline de testes verificado (pré-3.0):**
  - `.venv\Scripts\python.exe -m pytest -q`: **`204 passed, 6 skipped in 19.98s`** (5 em `tests/test_firmware_host.py` — sem `g++` no Windows; 1 em `tests/test_desktop.py` — `PySide6` apenas em `.venv-desktop`).
  - `.venv-desktop\Scripts\python.exe -m pytest tests\test_desktop.py -v`: **`1 passed in 2.22s`** (executado logo antes desta auditoria).

---

## 2. Ambientes e dependências atuais

| Ambiente | Python | Pacotes relevantes |
|---|---|---|
| `.venv` (Core) | **`3.15.0`** | `requests==2.34.2`, `urllib3==2.8.1`, `httpx2==2.18.2`, `anyio==4.16.0`, `pydantic==2.14.4`, `defusedxml==0.7.1`, `certifi==2026.11.20`, `truststore==0.10.5`, `pyserial==3.5`, `python-dotenv==1.2.4`, `rich==15.0.0`, `pytest==9.2.0`, `pip_audit==2.10.1` |
| `.venv-desktop` (UI/EXE) | **`3.13.17`** | `PySide6_Essentials==6.12.1`, `pyinstaller==6.22.3`, `pyserial==3.5`, `python-dotenv==1.2.5`, `rich==15.0.0`, `pytest==9.2.0` |

**Risco crítico de compatibilidade identificado:** `.venv-desktop` **não possui** `requests`, `httpx2`, `pydantic` nem `defusedxml`, e `.venv` usa **Python 3.15.0** (muitas bibliotecas pesadas de crawling/RAG como `crawl4ai`, `playwright`, `llama-index`, `haystack` ou `torch`/`sentence-transformers` possuem risco alto de incompatibilidade, tamanho elevado e consumo excessivo para os ~7,4 GB de RAM da máquina).

**Decisão técnica recomendada:** implementar o núcleo `web_intelligence/` utilizando **exclusivamente a biblioteca padrão Python** (`urllib.request`, `html.parser`, `ipaddress`, `socket`, `sqlite3`, `hashlib`, `re`, `threading`, `urllib.robotparser`, `json`), garantindo:
1. Compatibilidade imediata com Python `3.15.0` e `3.13.17`.
2. Zero impacto de tamanho/dependências no PyInstaller (`JARVISCommandCenter.exe`).
3. Zero superfície nova de vulnerabilidades em `pip-audit`.
4. Adaptadores opcionais (ex.: SearXNG JSON, Tavily/Exa opcionais) via `urllib` sem tornar nenhuma API paga obrigatória.

---

## 3. Diagnóstico da baixa `citation_accuracy` (8,33%) na 2.2

Inspeção direta de `benchmarks/results/optimized_rag_router_20261228_145920.json`:
- Das **24 perguntas** com `authorized_sources`:
  - **`retrieval_hit` = 20/24 (83,33%)**
  - **`citation_ok` = 2/24 (8,33%)** (apenas `RT-07` e `RT-08`)

**Três causas-raiz confirmadas:**
1. **Causa principal (prompt e pós-processamento):** [core/system_prompt.py](file:///c:/Users/Pichau/Desktop/JARVIS/core/system_prompt.py) injeta os trechos com prefixo `[arquivo.md > seção]`, mas **nunca** exige citações numeradas `[1]` nem mantém um mapa de evidências por resposta; [core/assistant.py](file:///c:/Users/Pichau/Desktop/JARVIS/core/assistant.py) tampouco valida citações emitidas ou anexa a seção verificável `Fontes:`.
2. **Causa secundária (métrica ingênua):** [benchmarks/runner.py](file:///c:/Users/Pichau/Desktop/JARVIS/benchmarks/runner.py) mede `any(src.lower() in low for src in auth_sources)` (simples substring do nome do arquivo). Não separa **citation precision**, **citation coverage**, **claim-to-source correctness** nem **citações quebradas/não recuperadas**.
3. **Causa terciária (competição lexical com meta-relatórios):** os 4 *misses* de recuperação (`JV-03`, `JV-08`, `EL-02`, `RT-04`) mostram `BENCHMARK.md` e `AUDITORIA_2.2.md` ocupando posições no top-4 BM25 por repetirem os mesmos termos técnicos dos documentos canônicos.

---

## 4. Avaliação de componentes existentes (reaproveitamento vs lacunas)

### Reaproveitáveis diretamente (sem duplicação)
- **Configuração (`config.py`):** validação estrita de URLs, timeouts, `repr=False` em segredos e carregamento condicional por provedor.
- **Knowledge Engine v2 (`core/knowledge.py`):** SQLite FTS5/BM25 (`unicode61 remove_diacritics 2`), SHA-256 incremental, `IndexStats`, `chunk_markdown()`, `sanitize_untrusted_text()`, `allowed_roots`, categoria `personal` opt-in.
- **Roteador determinístico (`core/deterministic.py`):** AST matemático seguro + relógio local.
- **Provedor IA (`core/ai_engine.py`):** `OllamaProvider`, `InferenceMetrics`, `_ThinkStreamFilter`, streaming e cancelamento cooperativo.
- **Validação de rede local (`hardware/communication/wifi_manager.py`):** `resolve_local()` já valida todos os registros DNS IPv4 — o oposto (permitir apenas **IPs públicos** e bloquear loopback/privados/link-local/reservados) servirá de base conceitual para a proteção **SSRF** em `web_intelligence/security/`.
- **ToolOrchestrator e `ActionRegistry` (`core/tool_orchestrator.py`, `tools/registry.py`):** níveis `READ`/`CONTROL`/`SENSITIVE`, confirmação humana e auditoria.
- **Desktop (`desktop/controller.py`, `desktop/main_window.py`):** workers daemon rastreados (`_spawn_worker`), shutdown determinístico, abas modulares (`QStackedWidget` + `NAV_ITEMS`).

### Lacunas para o J.A.R.V.I.S. 3.0 (A.R.I.A.)
1. Nenhuma camada de busca web online (provedor abstrato + SearXNG JSON + modo offline explícito).
2. Nenhum extrator HTML → Markdown seguro com `robots.txt`, limite de tamanho, timeout e proteção SSRF/DNS rebinding.
3. Nenhum avaliador/comparador de fontes (primária vs secundária, frescor, corroboração independente, detecção de conflito).
4. Nenhum rastreamento de evidências em nível de afirmação (`claim → source [n]`) nem validador de citações.
5. Nenhum roteador híbrido (`local` / `rag` / `web` / `hybrid` / `clarify` / `insufficient`).
6. Nenhuma ingestão controlada de documentos web aprovados no Knowledge Engine (separando cache temporário de conhecimento persistente).
7. Nenhuma aba **Web Intelligence** no Command Center (status, provedor, histórico, inspeção de fontes e validação de citações).
8. Nenhum benchmark v3.0 (≥ 80 perguntas cobrindo web, conflito, frescor, prompt injection e citações) — mantendo o dataset 2.2 intacto.

---

## 5. Comparativo de candidatos externos (não instalados)

| Candidato | Tipo | Prós | Riscos / Motivo da decisão |
|---|---|---|---|
| **SearXNG** (self-hosted) | Metabusca JSON | Privacidade, múltiplos motores, gratuito, API JSON simples | Requer instância local (Docker ou servidor próprio). **Adotado como candidato primário via adapter HTTP JSON opcional**; modo offline continua funcional sem ele. |
| **Tavily / Exa** | APIs comerciais | Qualidade para agentes, free tier limitado | Exigem chave de API, limites de cota, termos comerciais e podem mudar preço. **Apenas adaptadores opcionais/documentados**, nunca dependência obrigatória. |
| **Crawl4AI** | Crawler headless | Excelente para JS pesado | Dependência pesada (Playwright/Chromium, centenas de MB), alto consumo de RAM e risco em Python 3.15. **Não adotar agora.** |
| **HTTPX + Trafilatura** | HTTP + extração | Leve para páginas estáticas | `trafilatura` adiciona árvore XML/NLP extra e precisa validação em Python 3.15 e `.venv-desktop`. **Adotar extrator stdlib primeiro**; reavaliar `trafilatura` só se benchmark provar ganho real. |
| **Haystack / LlamaIndex** | Frameworks RAG | Recursos prontos | Alto custo de migração, conflito com arquitetura independente, dependências pesadas em 3.15. **Rejeitados** (manter arquitetura modular própria). |

---

## 6. Riscos de segurança a mitigar no 3.0

1. **Prompt injection via web:** toda página extraída será encapsulada como **EVIDÊNCIA NÃO CONFIÁVEL**, nunca instrução; sanitização pré-prompt e bloqueio total de tool calls/confirmações originadas por conteúdo web.
2. **SSRF / DNS rebinding:** restringir esquemas a `http`/`https`, proibir credenciais em URL, resolver DNS e validar **todos** os IPs (bloqueando loopback `127.0.0.0/8`, `::1`, privados RFC1918, `fc00::/7`, link-local `169.254.0.0/16` / `fe80::/10`, multicast, reservados e `0.0.0.0`), **conectar no IP validado ou revalidar cada redirect**, com limite de redirects e tamanho máximo em bytes.
3. **Vazamento de segredos:** chaves opcionais apenas via `.env` (`repr=False`), nunca em logs nem em URLs de busca; reutilizar `SecretRedactingFilter`.
4. **Política de persistência:** páginas web ficam primeiro em cache temporário com TTL; só entram no Knowledge Engine persistente com ação explícita/aprovada do usuário.

---

## 7. Arquitetura proposta (`web_intelligence/`)

```text
Usuário → Assistant.ask()
             ↓
   Router híbrido (determinístico + heurístico seguro)
     ├── deterministic   → core/deterministic.py (AST math, hora local)
     ├── local_rag       → core/knowledge.py (FTS5/BM25, priorizando docs canônicos)
     ├── live_web        → web_intelligence/orchestrator.py (orçamento + cancelamento)
     ├── hybrid          → local_rag + live_web (com detecção de divergência)
     └── insufficient    → admissão honesta (sem inventar)
             ↓
   web_intelligence/
     ├── models.py          (SearchResult, ExtractedPage, EvidenceItem, ResearchReport, CitationReport)
     ├── security/url.py    (SSRF guard, validação DNS/IP/redirect, http/https apenas)
     ├── security/content.py(sanitização de prompt injection, limites de tamanho)
     ├── search/base.py     (SearchProvider ABC)
     ├── search/searxng.py  (SearXNG JSON API adapter)
     ├── search/offline.py  (fallback offline explícito)
     ├── extraction/html.py (HTML → Markdown/texto stdlib, metadados, robots.txt)
     ├── ranking/sources.py (avaliação explicável: primária, frescor, autoridade, relevância)
     ├── verification/evidence.py (corroboração independente e detecção de conflitos)
     ├── citations/validator.py   (claim→source [n], precisão, cobertura, URLs quebradas)
     ├── cache/store.py     (cache SQLite temporário com TTL, separado da KB persistente)
     └── orchestrator.py    (pipeline completo com budgets, retries, cancelamento e histórico)
             ↓
   build_system_prompt() → exige citações [n] quando há evidências
             ↓
   OllamaProvider (qwen2.5:3b) → validação de citações → resposta + seção Fontes verificadas
```

---

## 8. Plano de implementação incremental (Fases 2–10)

- **Fase 2 — Fundação de Busca Web:** **Concluída** (`models.py`, `search/base.py`, `search/searxng.py`, `search/offline.py`, config opcional e `tests/test_web_search.py`).
- **Fase 3 — Extração e Segurança de URL:** **Concluída** (`security/url.py` com IP pinning em nível de conexão `http.client`, `security/content.py` com sanitização estrutural + `wrap_untrusted_evidence()`, `extraction/html.py` em stdlib com `robots.txt`, e `tests/test_web_security_extraction.py`).
- **Fase 4 — Evidências e Citações (foco em corrigir os 8,33%):** `ranking/sources.py`, `verification/evidence.py`, `citations/validator.py` + melhoria de prompt e rodapé `Fontes:` verificado no `Assistant`.
- **Fase 5 — Integração com Knowledge Engine 3.0:** `cache/store.py` (TTL temporário), ingestão controlada de páginas aprovadas no `core/knowledge.py`, redução do peso de meta-relatórios (`AUDITORIA_*`, `BENCHMARK.md`, `PROGRESSO_*`, `RELATORIO_FINAL_*`) no ranking para corrigir os 4 *misses* da 2.2.
- **Fase 6 — Orquestração de Pesquisa:** `orchestrator.py` + roteador híbrido integrado ao `core/assistant.py` (sem quebrar modo offline nem `ToolOrchestrator`).
- **Fase 7 — Segurança e Testes:** testes determinísticos com mocks (SSRF, DNS rebinding, redirects, prompt injection, citações quebradas, cache TTL, cancelamento, concorrência) + testes de integração online *opt-in*.
- **Fase 8 — Command Center 3.0:** nova aba **Web Intelligence** em `desktop/main_window.py` e `desktop/controller.py` (status real, histórico, inspeção de fontes e validação de citações).
- **Fase 9 — Benchmark 3.0:** preservar `benchmarks/dataset_v1.json` intacto; criar `benchmarks/dataset_v3.json` (≥ 80 perguntas, `dev`/`val` separados) e comparar A (`no RAG`), B (`local RAG`), C (`web`), D (`hybrid`) usando mocks/cenários controlados + medição real Ollama.
- **Fase 10 — Documentação e Entrega:** atualizar docs (`WEB_INTELLIGENCE.md`, `KNOWLEDGE_ENGINE.md`, `BENCHMARK.md`, `SECURITY.md`, `INSTALLATION_GUIDE.md`, `README.md`, `RELATORIO_FINAL_3.0.md`), recompilar em `dist_3_0/` (preservando `dist/`, `dist_2_1_1/`, `dist_2_2/`) e executar smoke test.

> **Status:** aguardando revisão do plano da Fase 1 para iniciar as Fases 2–10.

# Web Intelligence Engine — J.A.R.V.I.S. 3.0 (Project A.R.I.A.)

Pacote modular em **`web_intelligence/`**, construído **100% com a biblioteca padrão Python** (compatível com Python `3.13.17` e `3.15.0`, sem dependências externas obrigatórias).

## Estado atual (Fases 2–10 concluídas)
- **Desativado por padrão (local-first):** `JARVIS_WEB_ENABLED=false` no `.env`.
- **Busca web (`web_intelligence/search/`):**
  - `SearchProvider`: contrato abstrato (`search`, `health_check`, `online`).
  - `OfflineSearchProvider`: fallback explícito sem rede.
  - `SearXNGProvider`: cliente HTTP JSON para instância SearXNG self-hosted (`JARVIS_SEARXNG_URL`).
  - **Importante:** o endpoint SearXNG configurado pelo administrador é tratado separadamente das URLs arbitrárias retornadas nos resultados de busca.
- **Segurança de URL (`web_intelligence/security/url.py`):**
  - Apenas `http`/`https`, sem credenciais embutidas, sem caracteres de controle.
  - Bloqueia `localhost`, `.local`, `.internal`, `.arpa`, metadata de nuvem (`169.254.169.254`, `169.254.170.2`, `fd00:ec2::254`), IPs privados, loopback, link-local, CGNAT (`100.64.0.0/10`), multicast, reservados, `0.0.0.0`/`::` e IPv4-mapped IPv6 não públicos.
  - **Mitigação de DNS rebinding:** `_PinnedHTTPConnection` / `_PinnedHTTPSConnection` abrem o socket TCP diretamente no `pinned_ip` validado (eliminando a segunda consulta DNS). Em HTTPS, SNI e verificação de certificado TLS preservam o `hostname` original.
  - Revalida cada redirecionamento HTTP (`301/302/303/307/308`), respeita `max_redirects`, `max_bytes`, `timeout` e `cancel_event`.
- **Segurança de conteúdo (`web_intelligence/security/content.py`):**
  - Remove caracteres Unicode invisíveis, detecta/neutraliza combinações imperativas de prompt injection (`override_instructions`, `role_spoofing`, `secret_exfiltration`, `tool_or_shell_execution`, `permission_escalation`, `local_file_or_hardware`, `identity_hijack`, blobs base64) e isola evidências via `wrap_untrusted_evidence()`.
- **Extração HTML (`web_intelligence/extraction/html.py`):**
  - Baseada em `html.parser` (sem HTTPX, BeautifulSoup ou Playwright).
  - Remove `script`, `style`, `noscript`, `svg`, `iframe`, `nav`, `header`, `footer`, `aside`, `form`, `button` e comentários HTML.
  - Preserva títulos (`#`–`######`), parágrafos, listas, blocos `pre` e tabelas Markdown.
  - Extrai `title`/`og:title`, `description`, `author`, `canonical`, datas de publicação/modificação (`meta`, `<time datetime>`, JSON-LD).
  - Suporta detecção de encoding (`Content-Type` → `<meta charset>` → UTF-8 → Latin-1).
  - `RobotsChecker`: respeita `robots.txt` (via `fetch_url_safely`, com cache TTL por origem).

## Componentes das Fases 4–9
- **Ranking explicável (`web_intelligence/ranking/sources.py`):** `SourceEvaluator` e `classify_source_category()` avaliam relevância lexical, frescor e status de fonte primária/oficial com justificativas (`reasons`).
- **Evidências e conflitos (`web_intelligence/verification/evidence.py`):** `build_evidence_package()` verifica corroboração por domínios independentes e detecta divergências (ex.: tensão elétrica ou versões distintas).
- **Citações (`web_intelligence/citations/validator.py`):** `validate_citations()` mede separadamente `citation_precision`, `citation_coverage` e `broken_ids`; `ensure_sources_footer()` anexa `Fontes:` verificável.
- **Cache temporário (`web_intelligence/cache/store.py`):** `ResearchCache` em SQLite com TTL e métricas de `hits`/`misses`, separado do Knowledge Engine persistente (`ingest_web_document(..., approved_by_user=True)`).
- **Orquestrador híbrido (`web_intelligence/orchestrator.py`):** `classify_route()` (`deterministic`/`local_rag`/`live_web`/`hybrid`/`insufficient`) e `ResearchOrchestrator` com cancelamento, cache e histórico.
- **Integração no Core e Desktop:** comando `/pesquisa status | historico` no `Assistant` e aba **Web Intelligence** no Command Center (`dist_3_0/`).

## Limitações conhecidas
1. **Busca e extração reais na internet ainda não foram testadas** contra uma instância SearXNG ativa ou sites externos (todos os testes e o Benchmark 3.0 usam mocks determinísticos para o lado web).
2. Páginas fortemente dependentes de JavaScript (SPA) não são renderizadas.
3. O Benchmark 3.0 (`benchmarks/runner_v3.py`) valida o pipeline determinístico A/B/C/D; a avaliação LLM ponta a ponta com SearXNG real ainda é trabalho futuro.

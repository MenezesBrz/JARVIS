# Phase 2 — SearXNG Real-World Integration Validation (J.A.R.V.I.S. 3.1)

**Data:** 28/12/2026  
**Estado da integração real:** **`BLOCKED — EXTERNAL DEPENDENCY`** (nenhuma instância SearXNG local ativa; Docker não instalado)

## Verificações executadas
1. **Configuração em `.env` / `config.py`:**
   - Nenhuma variável `JARVIS_WEB_*` definida no `.env` real do usuário.
   - Padrões confirmados: `web_enabled=False`, `web_provider="offline"`, `searxng_url=""`, `searxng_engines=""`, `web_language="pt-BR"`, `web_timeout=8.0`, `web_max_results=5`.
   - O sistema permanece **offline por padrão**. O `.env` real **não** foi modificado.
2. **Probe real em `http://127.0.0.1:8080/search?q=test&format=json`:**
   - Resultado: `URLError: [WinError 10061] Nenhuma conexão pôde ser feita porque a máquina de destino as recusou ativamente`.
3. **Verificação de runtime para instância local:**
   - `docker`: **`DOCKER_NOT_FOUND`** (não instalado automaticamente, conforme diretiva).
4. **Validação determinística com mocks (`tests/test_web_search.py`):**
   - Pesquisa simples, idioma/freshness, deduplicação por URL, filtragem de URLs inseguras (`javascript:`, credenciais), consulta vazia, resultados vazios, HTTP 503, timeout, `URLError`, JSON inválido, formato inesperado e provedor offline: **todos aprovados**.

## Como habilitar futuramente (quando o usuário instalar Docker ou hospedar SearXNG)
1. Suba uma instância SearXNG **apenas em loopback** (`127.0.0.1:8080`), nunca exposta à internet pública, com `formats: [html, json]` habilitado em `settings.yml`.
2. Configure no `.env`:
   ```env
   JARVIS_WEB_ENABLED=true
   JARVIS_WEB_PROVIDER=searxng
   JARVIS_SEARXNG_URL=http://127.0.0.1:8080
   JARVIS_SEARXNG_ENGINES=duckduckgo,wikipedia,github
   JARVIS_WEB_LANGUAGE=pt-BR
   JARVIS_WEB_TIMEOUT=8
   JARVIS_WEB_MAX_RESULTS=5
   ```
3. Valide a conexão via `/pesquisa status` ou pela aba **Web Intelligence** do Command Center.

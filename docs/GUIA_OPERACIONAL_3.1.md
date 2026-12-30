# Guia Operacional — J.A.R.V.I.S. 3.1

## 1. Execução rápida
- **Terminal (Core):** `.\.venv\Scripts\python.exe main.py`
- **Desktop (dev):** `.\.venv-desktop\Scripts\python.exe -m desktop.app`
- **Desktop (`.exe`):** `.\dist_3_1\JARVISCommandCenter\JARVISCommandCenter.exe`

## 2. Ollama (IA local)
- Endpoint recomendado no `.env`: `JARVIS_OLLAMA_URL=http://127.0.0.1:11434/api/chat` (evita atraso IPv6 no Windows).
- Modelo padrão: `qwen2.5:3b` (`JARVIS_OLLAMA_KEEP_ALIVE=5m`).
- Comandos no chat: `/status`, `/modelos`, `/diagnostico`.

## 3. SearXNG e Web Intelligence (opcional — offline por padrão)
- Por padrão `JARVIS_WEB_ENABLED=false` (nenhuma busca sai da máquina).
- Para habilitar com instância SearXNG local (`127.0.0.1:8080`, nunca pública, com `format: json`):
  ```env
  JARVIS_WEB_ENABLED=true
  JARVIS_WEB_PROVIDER=searxng
  JARVIS_SEARXNG_URL=http://127.0.0.1:8080
  JARVIS_SEARXNG_ENGINES=duckduckgo,wikipedia,github
  JARVIS_WEB_LANGUAGE=pt-BR
  JARVIS_WEB_TIMEOUT=8
  JARVIS_WEB_MAX_RESULTS=5
  ```
- Comandos: `/pesquisa status`, `/pesquisa historico`.

## 4. Knowledge Engine e Cache
- Comandos: `/conhecimento status | listar | buscar <termo> | categorias | reindexar | remover <nome> confirmar`.
- Páginas web ficam em cache TTL temporário (`ResearchCache`) e só entram na base persistente com `approved_by_user=True`.

## 5. Segurança e limitações
- URLs externas passam por validação SSRF + IP pinning + revalidação de redirects (`web_intelligence/security/url.py`).
- Conteúdo web é sanitizado e isolado como evidência não confiável (`web_intelligence/security/content.py`).
- Wi-Fi TCP (ESP32) e Mobile API local não têm TLS embutido (uso restrito a loopback/LAN isolada/VPN).
- Hardware físico (ESP32 DevKitC-32 CH340C) permanece pendente de entrega.

# Phase 0 — Pre-Flight Audit (J.A.R.V.I.S. 3.1)

**Data:** 28/12/2026  
**Branch / Commit base:** `main` @ `7550f85` (alterações locais 2.1–3.0 preservadas; **38 linhas** em `git status --short`; nenhum commit/push realizado)

## Matriz de verificação

| Item | Estado | Classificação | Evidência |
|---|---|---|---|
| Python Core (`.venv`) | `Python 3.15.0` | **Confirmado por execução** | `.venv\Scripts\python.exe --version` |
| Python Desktop (`.venv-desktop`) | `Python 3.13.17` | **Confirmado por execução** | `.venv-desktop\Scripts\python.exe --version` |
| Consistência de pacotes (`.venv`) | `No broken requirements found.` | **Confirmado por execução** | `pip check` |
| SQLite + FTS5 | `SQLite 3.53.4`, `FTS5=True` | **Confirmado por execução** | Probe em `:memory:` |
| Ollama local (`127.0.0.1:11434`) | Online **`v0.40.26`** (`0,008s` `/api/version`, `0,044s` `/api/tags`) | **Confirmado por execução** | Probe HTTP local (fora do sandbox) |
| SearXNG (`127.0.0.1:8080`) | Recusada (`WinError 10061`) | **Bloqueado por dependência externa** | Sem instância local em execução |
| Docker | `DOCKER_NOT_FOUND` | **Bloqueado por dependência externa** | `Get-Command docker` |
| Builds anteriores | `dist/`, `dist_2_1_1/`, `dist_2_2/`, `dist_3_0/` todos presentes (`True`) | **Confirmado por inspeção** | `Test-Path` |
| Backups | `jarvis_code_pre_2_2_*.zip`, `jarvis_code_pre_3_0_*.zip`, patches e `localappdata_jarvis_db_*.db` preservados | **Confirmado por inspeção** | `Get-ChildItem` em `scratch\backups\` |
| Chaves em `.env` (sem valores) | `ANTHROPIC_API_KEY`, `JARVIS_PROVIDER`, `JARVIS_OLLAMA_MODEL`, `JARVIS_OLLAMA_NUM_CTX`, `JARVIS_OLLAMA_NUM_PREDICT`, `JARVIS_MAX_TOKENS`, `JARVIS_TIMEOUT`, `JARVIS_HISTORY_LIMIT`, `JARVIS_LOG_LEVEL` | **Confirmado por inspeção** | Nenhuma chave `JARVIS_WEB_*` definida → **offline por padrão** |
| Hardware físico (ESP32 / sensores) | Aguardando entrega | **Não verificado** | Nenhuma validação física |
| CIM (`RAM`/`CPU` nesta sessão) | Bloqueado pelo sandbox (`CimException`) | **Não verificado** | Referência anterior: Ryzen 5 5600GT, ~7,4 GB RAM |

## Divergências entre código e documentação
- `config.py` mantém `ollama_url` padrão em `http://localhost:11434/api/chat` (enquanto `.env.example` recomenda `http://127.0.0.1:11434/api/chat` para evitar fallback IPv6 no Windows). Mantido sem alterar o `.env` real do usuário.
- Nenhuma divergência crítica encontrada entre os relatórios 3.0 e os módulos em disco.

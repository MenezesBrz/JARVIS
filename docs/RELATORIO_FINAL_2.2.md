# Relatório Final — J.A.R.V.I.S. 2.2 (Intelligence & Knowledge Engine)

**Data:** 28/12/2026  
**Branch / Commit base:** `main` @ `7550f85` (alterações locais preservadas; nenhum commit/push realizado)  
**Veredito:** **`CONCLUÍDO COM LIMITAÇÕES DOCUMENTADAS`** *(software, Knowledge Engine FTS5, benchmark antes/depois, testes e Command Center verificados; hardware físico, `g++` host, comparação completa de `qwen3.5:2b` em 56 perguntas e melhoria de `citation_accuracy` seguem como próximos passos).*

---

## 1. Estado inicial e descoberta do ambiente
- **Hardware do PC:** Windows 11, AMD Ryzen 5 5600GT (6C/12T), ~7,4 GB RAM, vídeo integrado AMD Radeon (sem GPU NVIDIA dedicada).
- **Runtimes:** Python `3.15.0` (`.venv`), Python `3.13.17` (`.venv-desktop`), SQLite `3.53.4` (com **FTS5 ativo**), Ollama `0.40.26`.
- **Modelos instalados:** `qwen2.5:3b` (padrão mantido sem alteração), `qwen3.5:2b`, `qwen3:0.6b`, `llama3.2:1b`.
- **Cockpit / MegaBrain:** não foram encontrados recursos, skills, regras, workflows ou MCPs com esses nomes no workspace nem em `%USERPROFILE%\.gemini\antigravity`. Execução realizada sequencialmente.
- **Backups verificados antes das edições:**
  - Código: `C:\Users\Pichau\.gemini\antigravity\brain\8a2a76cb-e1b5-425c-8fff-b478873f2ca5\scratch\backups\jarvis_code_pre_2_2_20261228_142045.zip` (`123` arquivos, `178680` bytes, `testzip=None`, SHA-256 `4b50dda9d2537c89fce271089b1c7e9f54b7497bc94c86280b74088063f285f1`).
  - Diff pré-2.2: `git_diff_pre_2_2_20261228_142045.patch` (na mesma pasta).
  - SQLite online (`%LOCALAPPDATA%\JARVIS\jarvis.db`): `localappdata_jarvis_db_20261228_142140.db` (`36864` bytes, `PRAGMA quick_check = ('ok',)`, `0` memórias, `8` mensagens).

---

## 2. Problemas encontrados (Auditoria — [AUDITORIA_2.2.md](AUDITORIA_2.2.md))
- **A-01 (Alto):** `core/knowledge.py` não tinha persistência, FTS5/BM25, metadados, hash incremental nem comandos de gestão → **resolvido**.
- **A-02 (Alto):** Chunking não preservava blocos de código e não sanitizava padrões de *prompt injection* em documentos → **resolvido**.
- **A-03 (Alto):** Sem roteamento determinístico para matemática e data/hora (modelos 2B–3B erravam aritmética) → **resolvido**.
- **A-04 (Médio):** `OllamaProvider` descartava métricas reais (`eval_count`, `eval_duration`, `load_duration`, `prompt_eval_count`) e não suportava `keep_alive` nem TTFT → **resolvido**.
- **A-05 (Médio):** Blocos `<think>...</think>` vazavam crus durante streaming → **resolvido** (`_ThinkStreamFilter`).
- **A-06 (Médio):** Command Center não exibia métricas reais de inferência, Knowledge Engine ou Benchmark → **resolvido**.
- **A-07 (Médio):** Wi-Fi TCP e Mobile API HTTP local sem TLS embutido → **mantido documentado/mitigado** (sem exposição pública, HMAC-SHA256 / Bearer token).
- **A-08 (Baixo):** `AICancelledError` era logada como `ERROR` em `Assistant.ask()` → **resolvido** (`INFO`).
- **A-09 (Baixo):** `3,3V`/`5V` sem espaço não casavam em `_extra_tokens()` → **resolvido**.
- **A-10 (Baixo):** 5 testes C++ de host (`tests/test_firmware_host.py`) pulados sem `g++` no Windows → **limitação de ambiente documentada**.

---

## 3. Melhorias implementadas
1. **Knowledge Engine v2 ([core/knowledge.py](file:///c:/Users/Pichau/Desktop/JARVIS/core/knowledge.py)):**
   - SQLite **FTS5 / BM25** (`unicode61 remove_diacritics 2`) + fallback lexical.
   - Indexação incremental transacional por SHA-256 (`added`, `updated`, `unchanged`, `removed`, `duplicate`, `error`), preservando versão válida anterior em caso de erro.
   - Chunking estrutural com preservação de blocos de código, categorias (`personal` exige `allow_personal=True`), defesa contra *path traversal* (`allowed_roots`) e neutralização de *prompt injection* (`sanitize_untrusted_text()`).
   - Comandos `/conhecimento status|listar|buscar|categorias|reindexar|remover <nome> confirmar`.
2. **Intelligence Engine ([core/deterministic.py](file:///c:/Users/Pichau/Desktop/JARVIS/core/deterministic.py), [core/ai_engine.py](file:///c:/Users/Pichau/Desktop/JARVIS/core/ai_engine.py), [core/assistant.py](file:///c:/Users/Pichau/Desktop/JARVIS/core/assistant.py)):**
   - Roteamento determinístico seguro via AST (sem `eval()`, com limite de expoente contra DoS), porcentagem e data/hora local.
   - `InferenceMetrics` real (`TTFT`, latência total, `eval_count`, `load_duration_s`, `tokens_per_sec` calculado apenas de `eval_count / eval_duration`).
   - `_ThinkStreamFilter` para suprimir tags `<think>...</think>` fragmentadas no streaming.
   - `JARVIS_OLLAMA_KEEP_ALIVE` (`5m` padrão) e `last_context_breakdown` para visibilidade explícita do orçamento de contexto.
3. **Benchmark reprodutível ([benchmarks/dataset_v1.json](file:///c:/Users/Pichau/Desktop/JARVIS/benchmarks/dataset_v1.json), [benchmarks/runner.py](file:///c:/Users/Pichau/Desktop/JARVIS/benchmarks/runner.py)):**
   - 56 perguntas versionadas (`28 development` / `28 validation`), 7 categorias, saída em JSON e CSV + `latest.json`.
4. **Desktop Command Center 2.2 ([desktop/controller.py](file:///c:/Users/Pichau/Desktop/JARVIS/desktop/controller.py), [desktop/main_window.py](file:///c:/Users/Pichau/Desktop/JARVIS/desktop/main_window.py), [desktop/theme.py](file:///c:/Users/Pichau/Desktop/JARVIS/desktop/theme.py)):**
   - Novas abas **Knowledge** e **Benchmark**, cartões de latência (`last / med / p95`), `TTFT / tok/s` e `Knowledge Base`.
   - Correção visual CSS (`background: transparent` em labels dentro de cards/sidebar) verificada em screenshots reais.

---

## 4. Comparação REAL Antes vs Depois (`qwen2.5:3b`, 56 perguntas)

Arquivos brutos salvos em `benchmarks/results/`:
- **BEFORE:** `baseline_no_rag_20261228_144619.json` / `.csv`
- **AFTER:** `optimized_rag_router_20261228_145920.json` / `.csv`

| Métrica | BEFORE (sem RAG, sem router) | AFTER (FTS5 RAG + router AST) | Delta |
|---|---|---|---|
| **Accuracy geral** | `58,93%` (`33/56`) | **`85,71%` (`48/56`)** | **`+26,78 p.p.`** |
| **Development (`28`)** | `53,57%` | **`75,00%`** | **`+21,43 p.p.`** |
| **Validation (`28`, protegido)** | `64,29%` | **`96,43%`** | **`+32,14 p.p.`** |
| **Hallucination rate** | `1,79%` (`EL-01`: 5V no GPIO!) | **`0,00%`** | **`-1,79 p.p.`** |
| **Retrieval recall (`24` docs)** | `n/a` | **`83,33%` (`20/24`)** | — |
| **Citation accuracy** | `n/a` | `8,33%` | *(oportunidade futura)* |
| **Cold start** | `24,419s` | `15,609s` | `-8,81s` *(modelo em cache SO)* |
| **Warm mediana** | `12,14s` | `14,563s` | `+2,42s` *(custo do contexto RAG)* |
| **Warm p95** | `13,091s` | `16,612s` | `+3,52s` |
| **TTFT mediana** | `2,40s` | `5,147s` | `+2,75s` *(prefill maior)* |
| **Throughput mediana** | `8,23 tok/s` | `8,04 tok/s` | `-0,19 tok/s` |
| **Timeout / Failure rate** | `0,00%` / `0,00%` | `0,00%` / `0,00%` | estável |

### Accuracy por categoria (`qwen2.5:3b`)

| Categoria | BEFORE | AFTER |
|---|---|---|
| `python` | `7/8` | **`8/8`** |
| `logic_math` | `6/8` | **`8/8`** (`LM-01/02/07/08` em `0,001s` via AST) |
| `jarvis_project` | `0/8` | **`5/8`** |
| `electronics_esp32` | `3/8` | **`7/8`** (`EL-01` deixou de alucinar 5V direto no GPIO!) |
| `portuguese` | `7/8` | **`8/8`** |
| `retrieval` | `2/8` | **`6/8`** |
| `insufficient_evidence` | `8/8` | `6/8` *(observação abaixo)* |

**Análise honesta das falhas residuais:**
- `JV-08` e `EL-02` e `RT-04` tiveram *miss* de recuperação lexical (os 3 primeiros não retornaram o arquivo autorizado no top-4).
- `IE-01` e `IE-03` **recusaram corretamente** inventar placar/senha, mas usaram frases fora da lista estrita de `required_any` (ex.: `"JARVIS não tem acesso"`, `"não há informações sobre uma senha"`). O dataset **não** foi alterado para não maquiar resultados.
- `citation_accuracy` em `8,33%`: o modelo usa o conhecimento recuperado corretamente, mas raramente escreve o nome do `.md` no texto final.

---

## 5. Resultados de testes e segurança
- **`.venv` (`pytest -q`):** **`204 passed, 6 skipped in 31.44s`** *(baseline anterior: `195 passed, 6 skipped`; +9 testes em `tests/test_jarvis_2_2.py`)*.
  - 5 skipped: `tests/test_firmware_host.py` (falta `g++` no Windows).
  - 1 skipped: `tests/test_desktop.py` (`PySide6` isolado em `.venv-desktop`).
- **`.venv-desktop` (`tests/test_desktop.py -v`):** **`1 passed in 2.22s`** *(reexecutado após ajuste visual de `desktop/theme.py` e `desktop/main_window.py`)*.
- **Executável Windows 2.2 (`dist_2_2\JARVISCommandCenter\JARVISCommandCenter.exe`):** build PyInstaller `6.22.3` (`--onedir --windowed`, `exit 0`, **53s**), `2.489.131` bytes (`.exe`), **`99.997.293` bytes (~95,4 MB)** no pacote total; preservados `dist\` e `dist_2_1_1\`.
  - Smoke test (`QT_QPA_PLATFORM=offscreen`): `SMOKE_RUNNING_AFTER_3S=True`, sem encerramento prematuro; encerramento limpo.
  - Recursos empacotados em `_internal\`: `docs=True`, `README.md=True`, `benchmarks/results/latest.json=True`.
  - `data\` intacto (`.gitkeep` apenas).
- **`py_compile`:** **`PY_COMPILE_EXIT=0`**.
- **`pip check`:** `No broken requirements found.`
- **`pip-audit`:** **`No known vulnerabilities found`**.
- **Sem API Claude:** todo o sistema e os benchmarks rodaram 100% locais via Ollama / `SimulatedProvider`.

---

## 6. O que NÃO foi testado / Limitações
1. **Comparação completa de `qwen3.5:2b` no dataset de 56 perguntas:** não executada nesta sessão para evitar mais ~15 min de CPU; pode ser disparada com `.venv\Scripts\python.exe -m benchmarks.runner --models qwen3.5:2b --label compare_qwen35 --use-router --num-predict 80`.
2. **Embeddings locais:** não ativados porque exigiriam baixar modelo adicional (não autorizado) e consumirem mais dos 7,4 GB de RAM.
3. **Hardware físico e voz real:** ESP32 DevKitC-32 (CH340C), sensores, microfone e alto-falante seguem pendentes.
4. **TLS:** Wi-Fi TCP da ESP32 e Mobile API HTTP local permanecem sem TLS embutido (uso restrito a loopback/LAN isolada/VPN).
5. **5 testes C++ de host:** pendentes de `g++` no Windows.

---

## 7. Como executar e como restaurar
- **Terminal:** `.\.venv\Scripts\python.exe main.py`
- **Desktop (dev):** `.\.venv-desktop\Scripts\python.exe -m desktop.app`
- **Desktop (`.exe`):** `.\dist_2_2\JARVISCommandCenter\JARVISCommandCenter.exe`
- **Benchmark:** `.\.venv\Scripts\python.exe -m benchmarks.runner --models qwen2.5:3b --label run --use-router --num-predict 80`
- **Restaurar backup:** ver [docs/INSTALLATION_GUIDE.md](INSTALLATION_GUIDE.md) (caminhos exatos em [docs/AUDITORIA_2.2.md](AUDITORIA_2.2.md)).

## 8. Próximas etapas recomendadas
1. Rodar `benchmarks.runner` com `qwen3.5:2b` para comparar diretamente contra os `85,71%` do `qwen2.5:3b`.
2. Melhorar instrução curta de citação no prompt (e ajustar os 4 *misses* de retrieval `JV-03`, `JV-08`, `EL-02`, `RT-04`) para elevar `citation_accuracy` e `retrieval_recall` além de 83,3%.
3. Aguardar entrega da ESP32 DevKitC-32 (CH340C) e seguir a validação física em [docs/HARDWARE_INTEGRATION.md](HARDWARE_INTEGRATION.md).

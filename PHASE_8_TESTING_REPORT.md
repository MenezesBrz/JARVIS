# J.A.R.V.I.S. — Phase 8 Testing Report

## 1. Comandos exatos executados

- `git status --short`
- `.venv\Scripts\python.exe -m pytest -q`
- `.venv-desktop\Scripts\python.exe -m pytest tests\test_desktop.py -v`
- `.venv-desktop\Scripts\python.exe "C:\Users\Pichau\.gemini\antigravity\brain\8a2a76cb-e1b5-425c-8fff-b478873f2ca5\scratch\phase8_acceptance.py"`
- `.venv\Scripts\python.exe "C:\Users\Pichau\.gemini\antigravity\brain\8a2a76cb-e1b5-425c-8fff-b478873f2ca5\scratch\validate_ollama.py"` *(Ollama real local)*
- `$env:QT_QPA_PLATFORM='offscreen'; Start-Process -FilePath "dist\JARVISCommandCenter\JARVISCommandCenter.exe" -PassThru` *(verificação de startup e encerramento limpo)*
- `Get-ChildItem "dist\JARVISCommandCenter"` e `_internal\PySide6`

## 2. Resultados consolidados

| Suíte / Verificação | Ambiente / Tipo | Resultado exato | Duração |
|---|---|---|---|
| Suíte Python completa (`pytest -q`) | `.venv` (Python 3.15.0) — automatizado + simulado | **`184 passed, 6 skipped`** | `15.29s` |
| GUI Desktop (`test_desktop.py`) | `.venv-desktop` (Python 3.13.17, PySide6 6.12.1, `offscreen`) | **`1 passed`** | `0.59s` |
| Script de integração ponta a ponta (`phase8_acceptance.py`) | `.venv-desktop` — automatizado + simulado | **`PHASE_8_ACCEPTANCE_SCRIPT_PASSED`** (exit `0`) | — |
| Ollama real (`validate_ollama.py`) | `.venv` — **instância real** `qwen2.5:3b` (Ollama `v0.40.26`) | **`exit 0`** (todos os 8 checks OK) | `46s` |
| Executável PyInstaller (`JARVISCommandCenter.exe`) | Windows 11 (`offscreen`) | **`EXE_RUNNING_OK pid=8880`**, encerrado limpo | `3s` |

## 3. Detalhamento por área

### 1. Desktop ↔ Core (`.venv-desktop`, simulado)
- Startup e encerramento do Core via `JarVisController`: **OK**
- Troca de mensagens via sinais Qt (`chat_finished`): **OK**
- Não bloqueio da GUI durante provedor lento (`0.25s`): **OK** (`GUI ticks=9`)
- Exibição segura de erro de provedor indisponível (`chat_error`): **OK**
- Confirmação/recusa de ação `CONTROL` (`display.show`): **OK**
- Observação de shutdown: `baseline=1 after=2` (thread daemon de `refresh_status_async`/`refresh_models_async` finalizando consulta ao Ollama com timeout de 3 s; encerra junto ao processo sem bloquear a GUI).

### 2. Core ↔ Ollama (**instância REAL local**)
- `/status`: `Ollama: Online (v0.40.26, 4249.6 ms) — modelo pronto`, `Banco de dados: Íntegro (esquema v2)`
- `/modelos`: listou `qwen3:0.6b`, `qwen3.5:2b`, `qwen2.5:3b` (instalado), `llama3.2:1b` (`4068.0 ms`)
- `get_model_info("qwen2.5:3b")`: `capabilities=('completion', 'tools')`, `context_length=32768`, `Q4_K_M`
- `ask` normal: `elapsed=24.81s`, `reply='CONFIRMADO.'`, `ram_msgs=2`, `db_msgs=2`
- `ask` streaming: `elapsed=3.71s`, `chunks=9`, `reply='1 2 3 4 5'`, `ram_msgs=4`, `db_msgs=4`
- Cancelamento no meio do streaming: **`AICancelledError('Solicitação cancelada.')`**, `chunks_received=1`, `ram_unchanged=True`, `db_unchanged=True`
- Persistência após recarregar `Assistant`: `session_match=True`, `reloaded_msgs=4`
- Modelo inexistente (`modelo-inexistente:99b`): `AIError` claro com instrução `ollama pull`
- Servidor offline (`127.0.0.1:19999`): `AIError` claro

### 3. Core ↔ Tool Orchestrator (automatizado)
- `READ` com `allow_ai_read=True` executou com sucesso.
- `CONTROL` com argumento fora do limite (`v=999`), payload inválido (`"not-a-dict"`) e ferramenta inexistente (`os.system`): **todos rejeitados**.
- `SENSITIVE` (`relay.set`): **aguardando confirmação explícita**.
- Deduplicação bloqueou segunda chamada idêntica dentro de `0.5s`.
- **Achado menor registrado:** `audit_log()` registrou **3** entradas (`('r.ok', 'executed'), ('c.op', 'executed'), ('c.op', 'duplicate')`) — rejeições em `validate_ai_call()` ainda **não** entram no anel de auditoria (apenas chamadas que chegam a `execute_tool()`).

### 4. Desktop ↔ Hardware Bridge (**simulado — sem ESP32 física**)
- HMAC inválido recusado com erro `Autenticação recusada. Confira o token.`
- Conexão TCP válida ao `SimulatedESP32`, `HardwareRegistry` refletindo `esp32_main=connected`, `temperature=connected`, `presence=unavailable`
- Leitura de temperatura simulada (`24.5 °C`)
- Desconexão forçada seguida de reconexão automática (`reconnect_attempts >= 1`)
- `stop()` limpo (`state='disconnected'`, `last_error=''`)

### 5. Voice ↔ AI (**mockado — sem microfone/alto-falante real**)
- Backends locais detectados: todos `False` (opcionais, não instalados)
- `persist_audio=False` confirmado
- Erros de STT e TTS levam a `VoiceState.ERROR` sem crash
- Cancelamento durante `listen_once` não chama a IA e retorna a `VoiceState.IDLE`

### 6. Desktop Packaging (`dist\JARVISCommandCenter\`)
- Presentes: `JARVISCommandCenter.exe` (`2367653` bytes), `_internal\PySide6\Qt6Core.dll`, `Qt6Gui.dll`, `Qt6Network.dll`, `Qt6Svg.dll`, `Qt6Widgets.dll`, `plugins\`, `translations\`, `MSVCP140*.dll`.
- Executável iniciou sem erros (`EXE_RUNNING_OK pid=8880`) em modo `offscreen`.
- `default_user_data_dir()` aponta para `data/` em dev e `%LOCALAPPDATA%\JARVIS` quando `sys.frozen` é `True`.
- **Não** foi recompilado nem sobrescrito nesta Fase 8.

## 4. Testes pulados

- `tests/test_firmware_host.py`: **5 skipped** (falta `g++` nativo no Windows; `ArduinoJson.h` v7.4.3 já está presente via PlatformIO).
- `tests/test_desktop.py` (no `.venv`): **1 skipped** (PySide6 está instalado apenas em `.venv-desktop`, onde o teste **passa**).

## 5. Mudanças no código do repositório nesta Fase 8
Nenhuma alteração de código-fonte foi necessária — apenas a criação dos dois relatórios obrigatórios (`PHASE_8_TESTING_REPORT.md` e `PHASE_8_ACCEPTANCE_REPORT.md`). Nenhum dado de `data/` foi tocado.

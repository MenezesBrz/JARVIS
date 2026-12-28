# Ambiente de Desenvolvimento

## Windows 11 (ambiente principal atual)

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
if (!(Test-Path .env)) { copy .env.example .env }
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe main.py
```

Dependências:
- `requirements.txt`: `rich`, `python-dotenv` (execução local com Ollama ou simulado).
- `requirements-hardware.txt`: adiciona `pyserial` para ESP32 via USB.
- `requirements-anthropic.txt`: adiciona `anthropic` (opcional/pago).
- `requirements-dev.txt`: inclui todos acima + `pytest`.

## Linux (Arch Linux / VM)

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
[ -f .env ] || cp .env.example .env
.venv/bin/python -m pytest -q
.venv/bin/python main.py
```

Diferenças de plataforma:
- Em Linux, a porta serial costuma ser `/dev/ttyUSB0` ou `/dev/ttyACM0` (pode exigir grupo `uucp` no Arch ou `dialout` em Debian/Ubuntu).
- No Windows, a porta é `COMx` (ver Gerenciador de Dispositivos; requer driver CH340/CP210x conforme a placa).
- Permissões `0o600` (`restrict_file_permissions`) são aplicadas automaticamente em POSIX; no Windows não executam `chmod`.
- Nunca copie uma pasta `.venv` entre máquinas ou sistemas operacionais.

## Firmware (PlatformIO / g++)

Para compilar o firmware ESP32 ou rodar `tests/test_firmware_host.py`:
- Firmware real: instale PlatformIO (VS Code ou `pip install platformio`) e abra `firmware/esp32/`.
- Testes host no PC: instale `g++` (ex.: MSYS2/MinGW no Windows ou `gcc` no Arch) e defina `ARDUINOJSON_DIR` apontando para `ArduinoJson/src` v7.

## Como estender o projeto com segurança

- **Novo dispositivo/sensor:** adicione driver em `hardware/sensors/` ou `hardware/devices/`, comando validado em `jarvis_protocol.h` + `esp_hardware.h`, registro em `tools/hardware_actions.py` com `PermissionLevel` adequado e testes no `SimulatedESP32`.
- **Novo provedor de IA:** implemente subclasse de `AIProvider` em `core/ai_engine.py`, declare `ProviderCapabilities` honestas e adicione à fábrica `create_provider()` + validação em `config.py`.
- **Nova ferramenta:** registre em `ActionRegistry` com `ActionParam`, `PermissionLevel` explícito e testes de validação/recusa.

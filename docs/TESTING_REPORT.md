# Relatório de Testes Consolidado

## Resumo por ambiente

| Suíte / Ambiente | Comando | Resultado exato | Duração |
|---|---|---|---|
| Core + Memória + Protocolo + Hardware Simulado + Tools + Voice (`.venv`, Python 3.15.0) | `.venv\Scripts\python.exe -m pytest -q` | **`184 passed, 6 skipped`** | `16.73s` |
| Desktop Command Center GUI (`.venv-desktop`, Python 3.13.17, PySide6 6.12.1, `offscreen`) | `.venv-desktop\Scripts\python.exe -m pytest tests\test_desktop.py -v` | **`1 passed`** | `1.83s` |
| Auditoria de dependências (`.venv`) | `.venv\Scripts\python.exe -m pip check` | `No broken requirements found.` | — |
| Vulnerabilidades conhecidas (`.venv`) | `.venv\Scripts\python.exe -m pip_audit` | `No known vulnerabilities found` | — |
| Build Firmware ESP32 (`esp32dev`, PlatformIO 6.2.0, `espressif32@9.0.0`, ArduinoJson `7.4.3`) | `pio run -d firmware\esp32` | **`SUCCESS`** (RAM `8.7%`, Flash `30.5%`, 0 erros, 0 avisos) | `40.12s` |
| Build Windows EXE (PyInstaller 6.22.3, Python 3.13.17) | `pyinstaller ... desktop\app.py` | **`SUCCESS`** (`dist\JARVISCommandCenter\JARVISCommandCenter.exe`) | `48.4s` |
| Ollama **real** local (Fase 3, `qwen2.5:3b`, v0.40.26) | `validate_ollama.py` | `/status`, `/modelos`, `ask`, streaming, cancelamento sem corromper DB, reload, erro modelo ausente e servidor offline: **todos OK** | — |

## Testes pulados (justificados)

- **5 testes em `tests/test_firmware_host.py`**: `g++` nativo do Windows não está instalado (`ArduinoJson.h` v7.4.3 já está presente em `firmware/esp32/.pio/libdeps/esp32dev/ArduinoJson/src/`).
- **1 teste em `tests/test_desktop.py` (quando executado no `.venv`)**: `PySide6` está instalado apenas no ambiente isolado `.venv-desktop`, onde o teste **passa**.

## Testes físicos pendentes (hardware não entregue)
- Gravação/boot na ESP32 DevKitC-32 (CH340C)
- USB Serial real (`COMx`)
- Wi-Fi TCP e `psa_mac_compute` (HMAC-SHA256) na placa real
- Sensores/periféricos físicos (HLK-LD2410C, temperatura, OLED SSD1306, buzzer, MPU6050, TCA9548A, DFPlayer Mini)
- Captura de microfone e síntese de voz reais

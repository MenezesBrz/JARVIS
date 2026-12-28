# Catálogo de Componentes

Mapa de módulos existentes no repositório e suas dependências principais.

## Núcleo (`core/`)

| Módulo | Classe/Funções principais | Depende de |
|---|---|---|
| `core/ai_engine.py` | `AIProvider`, `ProviderCapabilities`, `OllamaProvider`, `AnthropicProvider`, `SimulatedProvider`, `create_provider`, `AIError`, `AICancelledError` | `config`, stdlib HTTP/JSON (`anthropic` apenas sob demanda) |
| `core/model_manager.py` | `ModelManager`, `OllamaStatus`, `InstalledModel`, `ModelDetails` | `config`, stdlib HTTP/JSON |
| `core/assistant.py` | `Assistant`, `_contains_sensitive_data`, `_contains_obvious_credential` | `config`, `core/*`, `memory/*`, `tools/hardware_actions` |
| `core/conversation.py` | `Conversation`, `ContextReport` | stdlib |
| `core/memory_analyzer.py` | `MemoryAnalyzer`, `is_question`, `normalize` | stdlib |
| `core/system_prompt.py` | `BASE_PROMPT`, `build_system_prompt` | stdlib |

## Persistência (`memory/`)

| Módulo | Classe/Funções principais | Depende de |
|---|---|---|
| `memory/database.py` | `Database` (SQLite v2, WAL, migrações, backup online, `health_check`, `delete_memory_and_set_session`) | `utils/logger`, `sqlite3` |
| `memory/memory_manager.py` | `MemoryManager`, `tokenize`, `normalize` | `memory/database` |
| `memory/memory_suggestions.py` | `MemorySuggestions`, `MemorySuggestion` | `memory/memory_manager` |

## Ferramentas (`tools/`)

| Módulo | Classe/Funções principais | Depende de |
|---|---|---|
| `tools/registry.py` | `ActionRegistry`, `Action`, `ActionParam`, `PermissionLevel`, `ToolResult`, `AuditEntry`, `ActionError` | stdlib |
| `tools/hardware_actions.py` | `HardwareCommands` | `tools/registry`, `hardware/communication/connection_manager` |

## Ponte de Hardware (`hardware/`)

| Módulo | Classe/Funções principais | Depende de |
|---|---|---|
| `hardware/service.py` | `HardwareService`, `HardwareState`, `COMMANDS` | `config`, `hardware/*` |
| `hardware/communication/transport.py` | `Transport`, `TransportError` | stdlib |
| `hardware/communication/message.py` | `Message`, `ProtocolError`, `encode`, `decode`, `MAX_MESSAGE_BYTES`, `MAX_JSON_DEPTH` | stdlib |
| `hardware/communication/protocol.py` | `LineBuffer`, `DuplicateFilter` | `hardware/communication/message` |
| `hardware/communication/connection_manager.py` | `ConnectionManager`, `HardwareError` | `message`, `protocol`, `transport` |
| `hardware/communication/serial_manager.py` | `SerialTransport`, `find_port` | `transport` (`pyserial` sob demanda) |
| `hardware/communication/wifi_manager.py` | `TcpTransport`, `resolve_local` | `transport`, `socket`, `ipaddress` |
| `hardware/sensors/temperature.py` | `TemperatureSensor`, `TemperatureReading` | `connection_manager` |
| `hardware/sensors/presence.py` | `PresenceSensor`, `PresenceReading` | `connection_manager` |
| `hardware/devices/display.py` | `Display` | `connection_manager` |
| `hardware/devices/buzzer.py` | `Buzzer` | `connection_manager` |

## Firmware (`firmware/esp32/`)

| Arquivo | Responsabilidade |
|---|---|
| `include/config.h` | Pinos e seleção de sensores/display (todos `-1` por segurança) |
| `include/secrets.example.h` | Modelo de credenciais Wi-Fi e `DEVICE_TOKEN` |
| `include/jarvis_protocol.h` | Protocolo v1 C++17, `FIRMWARE_VERSION`, `system.status`, `LineReader` |
| `include/ld2410.h` | Parser de quadros binários UART do sensor HLK-LD2410C |
| `include/esp_hardware.h` | Implementação `EspHardware` (init seguro, registro de erros, HMAC-SHA256) |
| `src/main.cpp` | Orquestrador fino: Serial, Wi-Fi TCP, eventos e `setup()`/`loop()` |
| `test_host/harness.cpp` | Harness C++ para testes de integração no PC |

## Utilitários e Testes

- `utils/logger.py`: `setup_logger`, `redact_secrets`, `SecretRedactingFilter`, `restrict_file_permissions`.
- `tests/fake_esp32.py`: `FakeTransport` e `SimulatedESP32` (endpoint TCP completo com HMAC e cache de duplicatas).

# Roadmap Técnico

## Concluído nesta revisão (software + simulação)
- Validação de configuração isolada por provedor, timeouts decimais e URL validada.
- Streaming NDJSON opcional com cancelamento seguro e diagnóstico de modelos Ollama (`/modelos`).
- Saída JSON estruturada validada em `AIProvider` / `OllamaProvider`.
- SQLite v2 com WAL, migrações versionadas, backup online (`/memoria backup`), exportação JSON (`/memoria exportar`), busca (`/memoria buscar`) e transação atômica em `/esquecer`.
- Filtro de perguntas em `MemoryAnalyzer`, bloqueio de credenciais óbvias em `/lembrar` e redação de segredos em logs.
- `ActionRegistry` com `PermissionLevel` (`READ`/`CONTROL`/`SENSITIVE`), schema JSON, deduplicação e auditoria.
- Ponte de hardware com estado unificado (`/hardware`), métricas de RTT/reconexão, cache de eventos e `resolve_local()` endurecido.
- `SimulatedESP32` TCP completo e comandos `/status`, `/diagnostico`, `/ferramentas`.
- Firmware modularizado (`0.2.0`) com `esp_hardware.h` e `system.status` (**pendente compilação e teste físico**).

## Próximos passos prioritários
1. **Compilar e testar firmware v0.2.0:** rodar PlatformIO e `tests/test_firmware_host.py` com `g++` + ArduinoJson v7.
2. **Integração física (Fases A–F):** validar ESP32 DevKitC-32 por USB, identificar sensores reais do kit e calibrar leituras.
3. **Chamada de ferramentas controlada pela IA (opcional):** integrar `validate_ai_call()` ao loop de chat com prompt de confirmação humana antes de qualquer ação `CONTROL`/`SENSITIVE`.
4. **Criptografia de transporte Wi-Fi:** avaliar TLS (ou túnel WireGuard/VPN local) antes de acionar qualquer atuador relevante pela rede.
5. **Busca semântica opcional:** embeddings locais via Ollama (`/api/embeddings`) como melhoria opcional sem remover o fallback lexical.
6. **Voz e visão (futuro):** manter `voice/` modular e opcional; avaliar `ESP32-CAM` ou webcam USB no PC em vez de `OV7670` na DevKitC-32.

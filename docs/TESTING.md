# Testes e Garantia de Qualidade

## Camadas de teste

| Arquivo | Camada | O que valida |
|---|---|---|
| `tests/test_jarvis.py` | Unitário/Core | Conversa, persistência, comandos, provedor Anthropic simulado |
| `tests/test_audit.py` | Regressão/API | Erros HTTP Anthropic, limites de comando, sanitização, Ctrl+C, validação de config por provedor |
| `tests/test_core_stability.py` | Falhas/Concorrência | Falha de escrita no banco, rollback, orçamento de contexto, concorrência, respostas Ollama malformadas |
| `tests/test_ollama.py` | Unitário IA | Payload, timeout, truncamento, resposta vazia, JSON inválido, HTTP 404 |
| `tests/test_memory.py` | Unitário Memória | Deduplicação sem acentos, categorias, ranking lexical, limites, exclusão |
| `tests/test_memory_analyzer.py` | Unitário | Padrões de sugestão e limites |
| `tests/test_memory_suggestions.py` | Unitário | Confirmação, cancelamento, sugestão única |
| `tests/test_protocol.py` | Unitário Protocolo | Encode/decode, mensagens inválidas, tamanho, `LineBuffer`, `DuplicateFilter` |
| `tests/test_hardware.py` | Integração simulada | Sensores/dispositivos, timeout, recusa, eventos, reconexão, serial/TCP simulados, `ActionRegistry` |
| `tests/test_engineering_upgrades.py` | Unitário + Simulador | Streaming NDJSON, cancelamento, saída estruturada, `ModelManager`, migração v2, transação atômica, redação de segredos, `PermissionLevel`, `SimulatedESP32` TCP completo, novos comandos |
| `tests/test_firmware_host.py` | Integração C++ (opcional) | Compila `jarvis_protocol.h` + `ld2410.h` no PC (pulado sem `g++` e `ArduinoJson`) |

## Como executar

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

## Diferença obrigatória entre simulação e hardware real

`tests/fake_esp32.py` (`FakeTransport` e `SimulatedESP32`) valida o pipeline Python completo (handshake, HMAC, `system.status`, cache de duplicatas, latência, eventos, indisponibilidade, desconexão e reconexão). **Testes com simulador NÃO comprovam funcionamento elétrico ou físico de placas ESP32, sensores ou atuadores.**

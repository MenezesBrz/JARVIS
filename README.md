# J.A.R.V.I.S.

Assistente pessoal independente em Python + Ollama (modelo local) + SQLite, com ponte de hardware para ESP32 central.

**Estado real (J.A.R.V.I.S. 2.2):** conversa, histórico, memória persistente SQLite v2 (WAL), **Knowledge Engine v2 com SQLite FTS5/BM25 e indexação incremental**, **roteamento determinístico seguro** (matemática AST e data/hora), diagnóstico de modelos Ollama, streaming NDJSON opcional com filtro `<think>` e métricas reais (`TTFT`, `tok/s`), **Desktop Command Center em PySide6** (`dist_2_2\JARVISCommandCenter\JARVISCommandCenter.exe`), **fundação local da Mobile API** (`api/server.py`), registro de ferramentas com classes de permissão/auditoria e simulador completo de ESP32 funcionam e têm testes automatizados. O firmware `v0.2.0` (`esp32dev`) **compila com sucesso** via PlatformIO (`0` erros, `0` avisos), mas **nunca rodou em placa física**. A camada de voz é modular/mockada (sem backends de áudio instalados) e a IA **não** executa ações físicas automaticamente.

## Arquitetura

```text
main.py (terminal Rich)
  └── core/assistant.py (orquestração, comandos, segurança de entrada/saída)
        ├── core/ai_engine.py (AIProvider: Ollama | simulado | Anthropic)
        ├── core/model_manager.py (disponibilidade, modelos e metadados Ollama)
        ├── core/knowledge.py (Knowledge Engine v2: SQLite FTS5/BM25 incremental + anti-injection)
        ├── core/deterministic.py (aritmética segura via AST, porcentagem, data/hora)
        ├── core/conversation.py (sessão e orçamento de contexto)
        ├── core/system_prompt.py (identidade e capacidades dinâmicas)
        ├── core/memory_analyzer.py (sugestões sem falsos positivos em perguntas)
        ├── memory/ (SQLite v2 com WAL, migrações, backup online e busca por palavras-chave)
        └── tools/ (ActionRegistry com READ/CONTROL/SENSITIVE, schema e auditoria)
              └── hardware/service.py (estado unificado, sensores, atuadores, eventos)
                    └── hardware/communication/ (protocolo v1, LineBuffer, reconexão)
                          ├── serial_manager.py (USB)
                          └── wifi_manager.py (TCP rede local + HMAC-SHA256)
```

Documentação completa em [`docs/`](docs/ARCHITECTURE.md).

## Instalação (Windows 11, PowerShell)

1. Instale o Python 3.10 ou mais novo e o [Ollama](https://ollama.com/download).
2. Baixe o modelo: `ollama pull qwen2.5:3b` (confira com `ollama list`).
3. Na pasta `JARVIS`:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (!(Test-Path .env)) { copy .env.example .env }
.\.venv\Scripts\python.exe main.py
```

Não é preciso chave de API para usar o Ollama. Credenciais da Anthropic são ignoradas quando `JARVIS_PROVIDER` não é `anthropic`. Para testar sem Ollama, use `JARVIS_PROVIDER=simulado`.

## Comandos

| Comando | Efeito |
|---|---|
| `/ajuda` | lista todos os comandos |
| `/status` | resumo de saúde verificado (app, IA, Ollama, SQLite, ESP32) |
| `/modelos` | lista modelos instalados no Ollama e verifica o modelo ativo |
| `/diagnostico` | diagnóstico técnico (capacidades, contexto, banco, hardware, auditoria) |
| `/ferramentas` | lista ações registradas, tipos e classes de permissão |
| `/lembrar <texto>` | salva memória (recusa credenciais óbvias) |
| `/memorias` | lista memórias salvas |
| `/memoria buscar <termo>` | busca por palavras-chave e categoria |
| `/memoria exportar` | exporta memórias em JSON dentro de `data/` |
| `/memoria backup` | cria backup consistente do SQLite em `data/` |
| `/conhecimento status\|listar\|buscar\|categorias\|reindexar\|remover` | gerencia o Knowledge Engine FTS5 (`remover` exige `confirmar`) |
| `/esquecer <n>` | apaga a memória e reinicia a sessão em transação atômica |
| `/pendente`, `/confirmar`, `/cancelar` | gerencia sugestão de memória |
| `/limpar` | inicia nova sessão sem apagar o histórico salvo |
| `/dispositivos` | estado resumido da ESP32 |
| `/hardware` | diagnóstico detalhado da conexão e módulos da ESP32 |
| `/temperatura`, `/presenca` | leituras de sensores |
| `/display <texto>`, `/buzzer [ms]` | atuadores (10 a 2000 ms) |
| `sair` | encerra o terminal |

## Testes

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -v
```

Os testes Python não exigem Ollama, internet, chave de API nem ESP32 física. Os testes C++ em `tests/test_firmware_host.py` são pulados quando `g++` ou `ArduinoJson` não estão disponíveis.

## Segurança e privacidade

- `.env`, `data/` (banco, logs e backups) e `firmware/esp32/include/secrets.h` estão no `.gitignore` e ficam em disco **sem criptografia**.
- Logs passam por redação automática de padrões comuns de chaves e tokens (`utils/logger.py`).
- A comunicação Wi-Fi TCP autentica via desafio/resposta `HMAC-SHA256`, mas **não é criptografada (sem TLS)**. Nunca exponha a porta `8765` à internet.
- Detalhes completos em [docs/SECURITY.md](docs/SECURITY.md).

## Índice de documentação

- [Arquitetura](docs/ARCHITECTURE.md) | [Componentes](docs/COMPONENTS.md) | [Fluxo de dados](docs/DATA_FLOW.md) | [Decisões de engenharia](docs/ENGINEERING_DECISIONS.md)
- [Motor de IA](docs/AI_ENGINE.md) | [Sistema de memória](docs/MEMORY_SYSTEM.md)
- [Ponte de hardware](docs/HARDWARE_BRIDGE.md) | [Especificação do protocolo](docs/PROTOCOL_SPECIFICATION.md) | [Firmware ESP32](docs/ESP32_FIRMWARE.md)
- [Inventário de hardware](docs/HARDWARE_INVENTORY.md) | [Plano de pinagem](docs/PINOUT_PLAN.md) | [Compatibilidade](docs/HARDWARE_COMPATIBILITY.md) | [Roteiro de hardware](docs/HARDWARE_INTEGRATION_ROADMAP.md)
- [Segurança](docs/SECURITY.md) | [Revisão de segurança](docs/SECURITY_REVIEW.md) | [Testes](docs/TESTING.md) | [Relatório de testes](docs/TESTING_REPORT.md) | [Ambiente de desenvolvimento](docs/DEVELOPMENT_SETUP.md) | [Instalação](docs/INSTALLATION_GUIDE.md) | [Troubleshooting](docs/TROUBLESHOOTING.md) | [Roadmap](docs/ROADMAP.md)
- [Integração física](docs/HARDWARE_INTEGRATION.md) | [Interface de voz](docs/VOICE_INTERFACE.md) | [Desktop Command Center](docs/DESKTOP_APPLICATION.md) | [Changelog](CHANGELOG.md)
- **J.A.R.V.I.S. 2.2:** [Knowledge Engine](docs/KNOWLEDGE_ENGINE.md) | [Benchmark](docs/BENCHMARK.md) | [Auditoria 2.2](docs/AUDITORIA_2.2.md) | [Progresso 2.2](docs/PROGRESSO_2.2.md) | [Relatório Final 2.2](docs/RELATORIO_FINAL_2.2.md)

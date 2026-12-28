# Fluxo de Dados

## 1. Ciclo de uma pergunta à IA

```mermaid
sequenceDiagram
    participant U as Usuário
    participant M as main.py
    participant A as Assistant
    participant Mem as MemoryManager/SQLite
    participant P as AIProvider (Ollama)

    U->>M: digita pergunta
    M->>A: ask(texto, on_token opcional)
    A->>Mem: facts_for_prompt(texto)
    Mem-->>A: memórias relevantes (<= 3000 chars)
    A->>A: build_system_prompt() + context_with(orçamento)
    A->>P: generate() ou generate_stream()
    P-->>A: resposta completa validada (ou AIError)
    A->>A: remove caracteres de controle e normaliza UTF-8
    A->>Mem: save_exchange() em transação SQLite
    alt falha no banco
        Mem-->>A: sqlite3.Error
        A-->>M: resposta + aviso (NÃO entra na RAM)
    else sucesso no banco
        A->>A: conversation.add_exchange()
        A->>A: MemoryAnalyzer.analyze() (ignora perguntas e dados sensíveis)
        A-->>M: resposta (+ aviso de sugestão apenas na tela)
    end
    M-->>U: exibe resposta
```

## 2. Ciclo de memória

1. **Sugestão:** `MemoryAnalyzer` verifica padrões de estudo/projeto/preferência/objetivo; ignora perguntas e `SENSITIVE_PATTERNS`. `MemorySuggestions` mantém no máximo 1 sugestão pendente em RAM.
2. **Persistência:** apenas `/lembrar` (recusando credenciais óbvias) ou `/confirmar` gravam em `memories`.
3. **Recuperação:** `MemoryManager` tokeniza a pergunta sem acentos e stop words, pontua sobreposição de conteúdo (`*3`) e categoria (`*2`), desempata por `importance` e `id`, e faz fallback para as 5 mais recentes se não houver match.
4. **Esquecimento:** `/esquecer <n>` executa `DELETE` da memória e atualização de `active_session_id` na **mesma transação SQLite**; só limpa a RAM depois do commit.

## 3. Ciclo de comando de hardware

```mermaid
flowchart LR
    U["Usuário (/buzzer 200)"] --> A["Assistant.run_command"]
    A --> HC["HardwareCommands"]
    HC --> R["ActionRegistry (valida schema, permissão, dedup, auditoria)"]
    R --> D["Device/Sensor (ex.: Buzzer)"]
    D --> CM["ConnectionManager.request"]
    CM --> T["SerialTransport ou TcpTransport"]
    T --> ESP["ESP32 / SimulatedESP32"]
    ESP -->|"ACK ou ERROR"| CM
    CM --> U
```

## 4. Propagação de erros

- `ConfigError`: encerramento limpo na inicialização em `main.py` (código `1`), sem traceback.
- `AIError` / `AICancelledError`: exibido ao usuário sem alterar histórico nem banco.
- `sqlite3.Error`: capturado em `Assistant.ask()` e `run_command()`; detalhes vão para `data/jarvis.log` (com redação de segredos).
- `TransportError`: fecha conexão e aciona reconexão com backoff exponencial limitado (1 s a 30 s).
- `HardwareError` / `ProtocolError` / `ActionError`: mensagem clara; nenhuma operação não confirmada é reportada como sucesso.

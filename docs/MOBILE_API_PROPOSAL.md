# Proposta Técnica — Futura Integração Mobile (Fase 11.4)

> [!IMPORTANT]
> A fundação local REST/JSON foi implementada em `api/server.py` (stdlib, `127.0.0.1` por padrão, Bearer token com `hmac.compare_digest`, limite de 64 KB). O aplicativo mobile em si e a camada TLS/VPN remota ainda **não** foram construídos.

## Princípios obrigatórios
1. **Nunca** expor a porta TCP `8765` da ESP32 nem o Ollama (`11434`) diretamente à internet.
2. **Reutilizar o Core existente:** o cliente mobile deve falar apenas com uma camada fina de API sobre `Assistant`, `ToolOrchestrator`, `HardwareRegistry` e `MemoryManager`.
3. **Sem autenticação caseira:** adotar mecanismos padrão (ex.: TLS + tokens efêmeros / pareamento OAuth/PKCE ou VPN privada como WireGuard/Tailscale para acesso remoto).

## Fronteiras sugeridas de API (futuro)

| Endpoint conceitual | Método | Permissão | Retorno |
|---|---|---|---|
| `/v1/status` | `GET` | `READ` | Saúde verificada (Core, Ollama, SQLite, ESP32) |
| `/v1/chat` | `POST` | `READ` | Resposta / stream SSE com cancelamento |
| `/v1/hardware` | `GET` | `READ` | Snapshot do `HardwareRegistry` |
| `/v1/tools/pending` | `GET` | `READ` | Ações `CONTROL`/`SENSITIVE` aguardando autorização |
| `/v1/tools/{id}/confirm` | `POST` | `SENSITIVE` | Confirmação explícita pelo usuário |
| `/v1/tools/{id}/reject` | `POST` | `CONTROL` | Recusa explícita pelo usuário |
| `/v1/memories` | `GET` / `POST` | `READ` / `CONTROL` | Listagem e criação validada de memórias |

## Deploy recomendado
- **Fase inicial (LAN):** HTTPS local (`127.0.0.1` ou sub-rede isolada) com certificado próprio/pareamento QR.
- **Fase remota:** apenas através de túnel VPN autenticado (ex.: WireGuard) — sem port forwarding no roteador.

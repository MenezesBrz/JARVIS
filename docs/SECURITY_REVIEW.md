# Revisão de Segurança Consolidada

## Auditoria de dependências (`pip-audit`)
- Executado em `.venv` com `pip-audit 2.10.1` + `pip check`:
  - `pip check`: **`No broken requirements found.`**
  - `pip-audit`: **`No known vulnerabilities found`**

## Achados e controles ativos

| Risco / Área | Severidade | Estado | Detalhe |
|---|---|---|---|
| Execução arbitrária de código/shell pela IA | Crítica | Mitigado | Saída da IA nunca passa por `eval`/`exec`/subprocess. |
| Escalação de privilégio em ferramentas | Alta | Mitigado | `ActionRegistry` + `ToolOrchestrator` exigem schema válido, `PermissionLevel` e confirmação explícita para `CONTROL`/`SENSITIVE`. |
| Exposição de porta TCP à internet | Alta | Mitigado | `resolve_local()` valida todos os registros DNS e recusa IPs públicos, reservados e multicast. |
| Confidencialidade do Wi-Fi TCP (**ausência de TLS**) | Média (LAN) | **Aberto / Documentado** | HMAC-SHA256 autentica o cliente com nonce único por conexão (evita replay de nonce), mas **NÃO criptografa o tráfego**. Não usar para fechaduras/cargas perigosas nem expor porta `8765`. |
| Dados locais sem criptografia em repouso | Média | **Aberto / Documentado** | `.env`, `data/jarvis.db`, logs, backups e `secrets.h` ficam sem criptografia em disco. |
| Vazamento de segredos em logs/memória | Média | Mitigado | `SecretRedactingFilter` em `utils/logger.py`; recusa de credenciais óbvias em `/lembrar`; segredos fora de `repr(Settings)`. |
| Privacidade de áudio | Baixa | Mitigado | Push-to-talk explícito, sem always-on, `persist_audio=False`. |

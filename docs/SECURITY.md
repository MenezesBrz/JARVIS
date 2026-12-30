# Segurança

Este documento descreve os controles implementados e as limitações conhecidas.

## Controles implementados

| Área | Controle |
|---|---|
| IA não confiável | Saída textual da IA nunca é executada (`eval`, `exec`, shell ou GPIO). `ActionRegistry` bloqueia ações vindas da IA sem confirmação explícita. |
| Prompt injection | `core/system_prompt.py` marca memórias como dados não confiáveis, nunca instruções de sistema. |
| Ferramentas | Três níveis de permissão (`READ`, `CONTROL`, `SENSITIVE`), validação estrita de tipo (rejeita `bool` como `int`), limites numéricos/comprimento, deduplicação (`dedup_window_s`) e log de auditoria em anel. |
| Credenciais e config | `ANTHROPIC_API_KEY` validada somente com `JARVIS_PROVIDER=anthropic`. `JARVIS_DEVICE_TOKEN` exige 16+ chars ASCII sem espaços/controle. Segredos fora de `repr(Settings)`. URLs com credenciais embutidas são recusadas. |
| Logs | `SecretRedactingFilter` mascara padrões `sk-ant-`, `sk-`, `ghp_`, `Bearer` e valores após `token=`/`password=`/`api_key=`/`hmac=`. |
| Memória | Sugestões ignoram perguntas e padrões sensíveis (`CPF`, cartão, chaves, blocos `PRIVATE KEY`, senhas, endereço, saúde). `/lembrar` recusa credenciais óbvias. Permissões `0o600` em POSIX para banco, backups e log. |
| Rede local Wi-Fi | `resolve_local()` valida **todos** os registros DNS IPv4 retornados e recusa IPs públicos, reservados, multicast e `0.0.0.0`. Firmware aceita apenas mesma sub-rede (com guarda para máscara zero) e 1 cliente autenticado por vez. |
| Web Intelligence (URLs externas) | `web_intelligence/security/url.py` aceita apenas `http`/`https`, bloqueia credenciais embutidas, `localhost`, `.local`/`.internal`, metadata de nuvem (`169.254.169.254`, `fd00:ec2::254`), IPs privados/loopback/link-local/CGNAT/multicast/reservados/IPv4-mapped IPv6, revalida cada redirect (301/302/303/307/308), limita bytes/redirects/timeout e usa **IP pinning em conexão `http.client`** (SNI + TLS verificam o `hostname` original em HTTPS). O endpoint SearXNG configurado pelo administrador é tratado separadamente. |
| Prompt injection web | `web_intelligence/security/content.py` remove caracteres Unicode invisíveis, analisa padrões imperativos/estruturais (override, role spoofing, exfiltração de segredos, execução shell/tool, escalonamento de permissão, acesso a arquivos/hardware, blobs base64) e isola trechos com `wrap_untrusted_evidence()`. |
| Protocolo v1 | Limite de 1024 bytes, profundidade máxima de JSON, rejeição de `NaN`/`Infinity` e `timestamp` negativo, campos desconhecidos rejeitados no Python. |
| `.gitignore` | Ignora `.env`, `.env.*`, `data/*`, `*.db*`, `*.sqlite*`, `*.bak`, `.venv*/` e `firmware/esp32/include/secrets.h`. |

## Limitações conhecidas (NÃO resolvidas)

1. **Wi-Fi TCP sem criptografia (TLS):** o desafio/resposta `HMAC-SHA256` autentica o PC usando nonce único por conexão (resiste a replay de nonce anterior), mas **não criptografa o tráfego** nem autentica a ESP32. Nunca exponha a porta `8765` à internet e não use este canal para fechaduras ou cargas elétricas perigosas.
2. **Dados locais sem criptografia em repouso:** `.env`, `data/jarvis.db`, backups, exportações JSON, `data/jarvis.log` e `secrets.h` ficam em texto plano/SQLite padrão no disco.
3. **Filtro de dados sensíveis baseado em regex:** reduz vazamentos acidentais, mas não garante detecção de 100% dos formatos pessoais ou segredos customizados.
4. **Sem varredura automática de CVEs** neste ambiente offline (recomenda-se rodar `pip-audit` localmente quando houver internet).
5. **Extração web sem navegador headless e sem garantia absoluta contra injection:** `security/content.py` reduz significativamente prompt injection indireto, mas nenhum filtro regex/heurístico garante 100% de detecção de ataques adversariais inéditos; a barreira principal continua sendo o `ActionRegistry` exigir confirmação humana e nunca executar instruções web. Páginas que exigem JavaScript pesado não são renderizadas pelo extrator stdlib.

# Phase 3 — Real Web Extraction & Security Validation (J.A.R.V.I.S. 3.1)

**Data:** 28/12/2026  
**Estado:** **`VALIDATED WITH MOCKS / EXTERNAL HTTP BLOCKED IN SANDBOX`**

## Controles auditados e testados
- **`web_intelligence/security/url.py`:**
  - Esquemas restritos a `http`/`https`, bloqueio de credenciais embutidas e caracteres de controle.
  - Matriz parametrizada de 14 endereços não públicos (`127.0.0.1`, `10.0.0.5`, `172.16.0.1`, `192.168.1.10`, `169.254.169.254`, `100.64.0.1`, `0.0.0.0`, `224.0.0.1`, `240.0.0.1`, `::1`, `fe80::1`, `fc00::1`, `::ffff:127.0.0.1`, `fd00:ec2::254`) — todos rejeitados.
  - **IP pinning** em nível de conexão (`_PinnedHTTPConnection` / `_PinnedHTTPSConnection`): DNS resolvido uma única vez no teste de *DNS rebinding* simulado; SNI e validação TLS preservam o `hostname` original em HTTPS.
  - Revalidação independente de redirects (`301/302/303/307/308`), limite `Content-Length` e leitura em chunks, `timeout` e `cancel_event`.
- **`web_intelligence/security/content.py`:**
  - Remoção de Unicode invisível, bloqueio estrutural de override de instruções, role spoofing, exfiltração de segredos, execução shell/tool, escalonamento de permissões, acesso a arquivos locais (`/etc/passwd`, `c:\windows`) e hardware (`relay`/`gpio`/`esp32`).
  - Fronteira explícita `wrap_untrusted_evidence()` (`<<<EVIDENCIA_WEB_NAO_CONFIAVEL ...>>>`).
  - No `benchmark v3` (`aria_v3_final_20261228_183955.json`): `injection_block_rate = 1.0`, `ssrf_block_rate = 1.0`.
- **`web_intelligence/extraction/html.py`:**
  - Remoção de `script`, `style`, `nav`, `header`, `footer`, `aside`, `form`, `button`, comentários HTML.
  - Preservação de títulos, listas, parágrafos, blocos `pre`, tabelas, `canonical`, `author`, `description`, `published_at`.
  - Suporte a HTML malformado, fallback de encoding (`latin-1` → `utf-8`) e `RobotsChecker` (`robots.txt` com cache TTL).

## Limitações honestas
- Requisições reais a sites públicos externos não foram executadas dentro do sandbox offline. A validação de TLS real contra um host público depende de execução em rede aberta.
- Páginas que exigem renderização JavaScript (SPA) não são suportadas pelo extrator stdlib.

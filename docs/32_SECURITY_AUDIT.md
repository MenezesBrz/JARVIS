# Phase IX — Security Audit (J.A.R.V.I.S. 3.2)

**Data:** 28/12/2026  
**Estado:** **`VERIFIED (SOFTWARE CONTROLS)`**

| Área | Controle | Estado |
|---|---|---|
| SSRF / DNS rebinding | `security/url.py` + IP pinning em `http.client` + revalidação de redirects | **VALIDATED (mocks)** |
| Credenciais em URL / limites / cancel | `normalize_and_validate_url()` + `_read_bounded()` + `cancel_event` | **VALIDATED (mocks)** |
| Prompt injection / conteúdo não confiável | `security/content.py` + `wrap_untrusted_evidence()` (`100%` no `dataset_v3`) | **VALIDATED (mocks)** |
| Permissões de ferramentas / hardware | `ActionRegistry` (`READ`/`CONTROL`/`SENSITIVE`) + confirmação humana | **VALIDATED** |
| Mobile API auth / TLS | Bearer `compare_digest`, 64 KB cap, loopback default, **TLS 1.2+ opcional adicionado** | **VALIDATED** |
| Cache / SQLite | TTL separado da KB persistente + aprovação obrigatória `ingest_web_document` | **VALIDATED** |
| Segredos | `repr=False`, `SecretRedactingFilter`, `.env` ignorado no Git | **VALIDATED** |
| Wi-Fi TCP ESP32 | HMAC-SHA256 + nonce + LAN-only; **sem TLS embutido** | **LIMITAÇÃO DOCUMENTADA** |

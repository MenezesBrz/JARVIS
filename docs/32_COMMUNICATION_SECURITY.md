# Phase V — Communication Security & TLS (J.A.R.V.I.S. 3.2)

**Data:** 28/12/2026  
**Estado:** **`IMPLEMENTED (MOBILE API TLS 1.2+)` / `LIMITATION DOCUMENTED (ESP32 TCP)`**

- **Mobile API ([api/server.py](file:///c:/Users/Pichau/Desktop/JARVIS/api/server.py)):**
  - Adicionado suporte opcional a **TLS 1.2+** via `tls_certfile` e `tls_keyfile` (`ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)`, `minimum_version = ssl.TLSVersion.TLSv1_2`).
  - Configuração parcial (só cert ou só key) ou arquivo inválido é **rejeitada imediatamente** com `MobileAPIError`.
  - Mantido bind em `127.0.0.1` por padrão, `Bearer` token em tempo constante (`hmac.compare_digest`), limite de 64 KB e `_StrictHTTPServer` (`allow_reuse_address = False`).
- **Wi-Fi TCP ESP32 (`hardware/communication/wifi_manager.py`):**
  - Mantém `HMAC-SHA256` com nonce único por conexão e restrição a IPs locais/privados (`resolve_local()`).
  - **Limitação explícita:** sem TLS embutido na ESP32 (uso restrito a LAN isolada/VPN; nunca expor porta `8765` à internet).

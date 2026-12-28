# Troubleshooting

| Sintoma | Causa provável | Ação |
|---|---|---|
| `/status` demora ~4 s no Windows | `localhost` pode tentar IPv6 `::1` antes de `127.0.0.1` | Defina `JARVIS_OLLAMA_URL=http://127.0.0.1:11434/api/chat` no `.env` |
| `Modelo não encontrado no Ollama` | Tag ausente localmente | `ollama list` e depois `ollama pull <modelo>` |
| `Não foi possível conectar ao Ollama` | Serviço Ollama fechado | Abra o aplicativo Ollama |
| `Porta COM não encontrada` | Cabo só de carga ou driver CH340C ausente | Troque o cabo e instale driver WCH CH340 |
| `test_firmware_host.py` pulado | Falta `g++` no Windows | Instale MSYS2/MinGW-w64; `ArduinoJson.h` v7.4.3 já está em `firmware/esp32/.pio/libdeps/` |
| `mbedtls_md_hmac` não declarado (Arduino-ESP32 4.x) | Mudança para MbedTLS 4.0 / TF-PSA-Crypto | Já corrigido em `firmware/esp32/include/esp_hardware.h` usando `psa_mac_compute` |
| Desktop `.exe` sem dados/histórico do repo | Comportamento esperado | O `.exe` usa `%LOCALAPPDATA%\JARVIS` para manter dados e logs fora da pasta de instalação |

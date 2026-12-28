# Guia de Preparação para Integração Física — ESP32 DevKitC-32 (CH340C)

> [!IMPORTANT]
> Todos os componentes físicos foram comprados, mas **ainda aguardam entrega**. Nenhum teste físico de USB, tensão, firmware ou sensor foi realizado.

## 1. Driver USB-Serial (CH340C) no Windows 11
- A placa **ESP32 DevKitC-32 com CH340C** utiliza VID USB `0x1A86` (já reconhecido por `ESP32_USB_VENDORS` em `hardware/communication/serial_manager.py`).
- No Windows 11, verifique no **Gerenciador de Dispositivos → Portas (COM e LPT)** se aparece `USB-SERIAL CH340 (COMx)`. Caso apareça com ícone de alerta, instale o driver oficial WCH CH340/CH341.
- Use cabo USB **de dados** (não apenas de carga).

## 2. Identificação da porta serial
- `pyserial 3.5` já está instalado em `.venv` e `.venv-desktop`.
- `list_serial_ports()` em `hardware/communication/serial_manager.py` retorna porta, descrição, VID, PID e `esp32_likely`.
- No `.env`, use `JARVIS_HARDWARE=serial` e `JARVIS_SERIAL_PORT=auto` (ou `COM5` como exemplo explícito).

## 3. Gravação do firmware (quando a placa chegar)
1. Confirme `firmware/esp32/include/config.h` (todos os pinos iniciam em `-1`).
2. Para compilar sem gravar:
   ```powershell
   & "$env:USERPROFILE\.platformio\penv\Scripts\pio.exe" run -d firmware\esp32
   ```
3. Para gravar com a placa conectada (feche o JARVIS antes):
   ```powershell
   & "$env:USERPROFILE\.platformio\penv\Scripts\pio.exe" run -d firmware\esp32 -t upload
   ```
4. **Não** deixe o monitor serial do PlatformIO aberto enquanto o JARVIS usa a porta COM.

## 4. Logs e estados esperados
- Ao conectar, o `ConnectionManager` executa `system.hello` (repetindo enquanto a placa reinicia pela abertura da serial).
- Estados canônicos (`DeviceState`): `connected`, `disconnected`, `connecting`, `unavailable`, `error`, `simulated`.
- `/hardware` exibe `device_id`, `firmware`, módulos declarados vs ausentes, RTT de ping e reconexões.

## 5. Wi-Fi TCP (opcional)
- Copie `firmware/esp32/include/secrets.example.h` para `include/secrets.h` (ignorado pelo Git).
- Gere um token aleatório de 16+ chars ASCII:
  ```powershell
  py -c "import secrets; print(secrets.token_hex(16))"
  ```
- **Nunca** exponha a porta `8765` à internet. O canal usa HMAC-SHA256 para autenticação, mas **não possui criptografia TLS**.

## 6. Segurança elétrica e encerramento
- Os pinos da ESP32 operam em **3,3 V** e **não são tolerantes a 5 V**.
- Nunca alimente relés, motores, servos ou buzzers de alta corrente diretamente pelo GPIO.
- Para encerramento seguro, feche o JARVIS (`/sair` ou botão `Stop Core`) antes de desconectar o cabo USB.

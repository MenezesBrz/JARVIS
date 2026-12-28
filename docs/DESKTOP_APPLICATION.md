# JARVIS Desktop Command Center

Aplicação desktop Windows criada em `desktop/` como camada gráfica desacoplada que orquestra o **mesmo JARVIS Core** (sem criar uma segunda IA).

## Escolha tecnológica: PySide6 (`PySide6-Essentials==6.12.1`)
- **Por quê:** widgets nativos Qt 6, QSS escuro limpo, sinais/slots thread-safe entre workers e GUI, sem o peso do Chromium/WebEngine e excelente suporte no PyInstaller.
- **Ambiente isolado:** `.venv-desktop` (Python `3.13.17`) — o `.venv` do terminal (`Python 3.15.0`) permanece intacto.

## Arquitetura (`desktop/`)
- [app.py](file:///c:/Users/Pichau/Desktop/JARVIS/desktop/app.py): ponto de entrada (`QApplication`).
- [controller.py](file:///c:/Users/Pichau/Desktop/JARVIS/desktop/controller.py): `JarVisController` — gerencia `start_core()`, `stop_core()`, threads de chat/status/modelos, `ToolOrchestrator`, `HardwareRegistry`, portas seriais e `default_user_data_dir()` (`%LOCALAPPDATA%\JARVIS` quando empacotado em `.exe`).
- [main_window.py](file:///c:/Users/Pichau/Desktop/JARVIS/desktop/main_window.py): 8 seções — **Dashboard**, **AI Chat**, **Hardware**, **Sensors**, **Voice**, **Diagnostics**, **Memory**, **Settings**.
- [theme.py](file:///c:/Users/Pichau/Desktop/JARVIS/desktop/theme.py): tema escuro técnico e tokens de estado (`online`, `offline`, `simulated`, `connecting`, `error`, `awaiting`).

## Garantias
- A GUI **nunca** trava durante inferência Ollama ou consultas de rede (workers em background).
- A GUI **nunca** manipula hardware diretamente nem ignora o `ActionRegistry`.
- Ações `CONTROL`/`SENSITIVE` propostas pela IA aparecem na fila de **Ações Aguardando Confirmação** em *Diagnostics*.
- Nenhum segredo ou modelo de IA é embutido no executável.

## Como executar em desenvolvimento
```powershell
.\.venv-desktop\Scripts\python.exe -m desktop.app
```

## Compatibilidade futura com Mobile
A separação `MainWindow -> JarVisController -> Assistant/ToolOrchestrator/HardwareRegistry` permite expor futuramente uma API local autenticada (HTTP/WebSocket restrito à LAN/VPN com pareamento e TLS) sem reescrever o Core nem misturar lógica de negócio na GUI.

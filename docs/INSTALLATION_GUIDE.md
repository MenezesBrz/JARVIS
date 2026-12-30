# Guia de Instalação, Benchmark e Recuperação

## 1. JARVIS Terminal Core (`.venv`, Python 3.15)
```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
if (!(Test-Path .env)) { copy .env.example .env }
.\.venv\Scripts\python.exe main.py
```

Não é necessária chave da API Claude/Anthropic para usar o Ollama. Para usar outro modelo instalado, ajuste `JARVIS_OLLAMA_MODEL` no `.env` (ex.: `qwen2.5:3b` ou `qwen3.5:2b`). Use `http://127.0.0.1:11434/api/chat` para evitar atraso de resolução IPv6 de `localhost` no Windows.

## 2. JARVIS Desktop Command Center (`.venv-desktop`, Python 3.13)
```powershell
& "C:\Users\Pichau\AppData\Local\Programs\Python\Python313\python.exe" -m venv .venv-desktop
.\.venv-desktop\Scripts\python.exe -m pip install -r requirements-desktop.txt pytest
.\.venv-desktop\Scripts\python.exe -m desktop.app
```

## 3. Gerar executável Windows (`.exe`)
```powershell
.\.venv-desktop\Scripts\pyinstaller.exe --noconfirm --clean --onedir --windowed --name JARVISCommandCenter --distpath dist_2_2 --paths . --hidden-import serial.tools.list_ports --hidden-import api.server --hidden-import core.knowledge --hidden-import core.deterministic --add-data "docs;docs" --add-data "README.md;." --add-data "benchmarks/results/latest.json;benchmarks/results" --exclude-module anthropic --exclude-module pytest desktop\app.py
```
Saída: `dist_2_2\JARVISCommandCenter\JARVISCommandCenter.exe`. O executável armazena dados e logs fora da pasta de instalação, em `%LOCALAPPDATA%\JARVIS`.

## 4. Firmware ESP32 (PlatformIO Core 6.2.0)
```powershell
& "$env:USERPROFILE\.platformio\penv\Scripts\pio.exe" run -d firmware\esp32
```

## 5. Benchmark e Testes
```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv-desktop\Scripts\python.exe -m pytest tests\test_desktop.py -v
.\.venv\Scripts\python.exe -m benchmarks.runner --models qwen2.5:3b --label check --use-router --num-predict 80
```

## 6. Backup e Recuperação
- **Criar backup online do banco:** execute `/memoria backup` dentro do JARVIS (salva em `data/jarvis_backup_AAAAMMDD_HHMMSS.db`).
- **Restaurar banco de dados (com o JARVIS fechado):**
  1. Faça uma cópia do arquivo atual `jarvis.db` (e remova/renomeie eventuais `jarvis.db-wal` e `jarvis.db-shm`).
  2. Copie o backup verificado para `data\jarvis.db` (terminal) ou `%LOCALAPPDATA%\JARVIS\jarvis.db` (executável `.exe`).
- **Desfazer alterações de código:** o backup pré-2.2 (zip + diff patch) e o backup SQLite online estão registrados em [docs/AUDITORIA_2.2.md](AUDITORIA_2.2.md).

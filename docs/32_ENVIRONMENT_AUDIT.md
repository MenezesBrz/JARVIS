# Phase I — Environment Audit (J.A.R.V.I.S. 3.2)

**Data:** 28/12/2026  
**Branch / Commit base:** `main` @ `7550f85` (`53` linhas em `git status --short`; alterações locais preservadas; nenhum commit/push realizado)

## Causa exata do exit code 1 na Phase 0 da versão 3.1
Na Phase 0 da 3.1, o comando PowerShell executou `Get-CimInstance Win32_OperatingSystem` e `Get-CimInstance Win32_Processor` **dentro do sandbox**, que bloqueia acesso CIM (`Microsoft.Management.Infrastructure.CimException`), fazendo o script terminar com `Command exited with code 1` mesmo com todos os demais checks (`git`, `python`, `pip check`, `dists`, `backups`) concluídos.

## Inventário confirmado
| Item | Estado |
|---|---|
| `.venv` | `Python 3.15.0` |
| `.venv-desktop` | `Python 3.13.17` |
| `winget` | Disponível (`WindowsApps\winget.exe`) |
| `choco` / `scoop` | Ausentes |
| `wsl` | `C:\Windows\system32\wsl.exe` presente |
| `docker` | Ausente (`MISSING`) |
| `g++` / `gcc` / `clang++` / `cl` | Ausentes no `PATH` e em `C:\msys64`, `C:\mingw64`, `C:\Program Files\LLVM` |
| `ArduinoJson.h` (v7.4.3) | Presente em `firmware\esp32\.pio\libdeps\esp32dev\ArduinoJson\src\ArduinoJson.h` |
| Builds preservados | `dist/`, `dist_2_1_1/`, `dist_2_2/`, `dist_3_0/`, `dist_3_1/` (`True`) |
| Backups preservados | `jarvis_code_pre_2_2_*.zip`, `jarvis_code_pre_3_0_*.zip`, patches e `localappdata_jarvis_db_*.db` |

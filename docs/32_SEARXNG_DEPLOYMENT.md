# Phase II — SearXNG Deployment Evaluation (J.A.R.V.I.S. 3.2)

**Data:** 28/12/2026  
**Estado:** **`BLOCKED — APPROVAL REQUIRED FOR OS/CONTAINER SETUP`**

## Diagnóstico
- `docker`: **não instalado**.
- `wsl`: `wsl.exe` presente, mas **nenhuma distribuição Linux instalada** (`WSL1` desativado; requer habilitação de componente opcional / configuração de SO).
- `127.0.0.1:8080`: sem instância SearXNG ativa (`WinError 10061`).

Conforme as salvaguardas da Seção 15 (não alterar configuração crítica do SO / Hyper-V / reinicialização / serviços externos sem aprovação explícita), **Docker Desktop** e distribuições **WSL2** não foram instalados silenciosamente.

## Opções para o usuário ativar futuramente
1. **Docker Desktop (recomendado):** instalar Docker Desktop com backend WSL2, subir SearXNG restrito a `127.0.0.1:8080` com `formats: [html, json]` e configurar `JARVIS_WEB_ENABLED=true`, `JARVIS_WEB_PROVIDER=searxng`, `JARVIS_SEARXNG_URL=http://127.0.0.1:8080` no `.env`.
2. **WSL2 Ubuntu + SearXNG nativo:** executar `wsl --install -d Ubuntu` e instalar SearXNG em loopback.

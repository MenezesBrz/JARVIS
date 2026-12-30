# Phase III — Citation Engine 3.2 (J.A.R.V.I.S. 3.2)

**Data:** 28/12/2026  
**Estado:** **`IMPLEMENTED & TESTED`** (`web_intelligence/citations/engine.py`)

## Solução implementada para a falha de `0/6` citações inline da 3.1
Em vez de depender exclusivamente de um modelo local `3B` emitir `[1]` espontaneamente, foi implementado **`associate_and_cite()`**:
1. Divide o corpo da resposta em sentenças (`ClaimLink`).
2. Ignora perguntas (`?`) e recusas explícitas (`"não tenho acesso"`, `"evidência insuficiente"`, etc.).
3. Normaliza tokens (sem acentos, sem stopwords) e mede sobreposição real contra cada `EvidenceItem`.
4. **Insere `[n]` determinísticamente** apenas quando `overlap >= 2` ou `ratio >= 0,22` (até `2` fontes por sentença).
5. **Nunca fabrica citações:** sentenças factuais sem evidência correspondente ficam **sem** `[n]` e são registradas em `unsupported_claims`.
6. Anexa o rodapé verificável `Fontes:` e calcula `CitationValidationReport` (`precision`, `coverage`, `broken_ids`).

Integrado diretamente em [core/assistant.py](file:///c:/Users/Pichau/Desktop/JARVIS/core/assistant.py) (`last_citation_report` agora inclui `unsupported_claims`).

## Testes (`tests/test_citation_engine_32.py`)
- Associação correta `[1]` e `[2]` + detecção de afirmação inventada (`"Marte"`) como `unsupported_claim` (`precision=1.0`, `coverage=1.0`, `broken_ids=()`).
- Recusas e perguntas não recebem citações falsas.
- Fontes vazias retornam resposta intacta.

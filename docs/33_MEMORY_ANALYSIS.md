# Phase VIII — Conversation & Memory Analysis (J.A.R.V.I.S. 3.3)

**Data:** 28/12/2026  
**Estado:** **`VALIDATED`**

## Comportamento verificado de *"Contexto reiniciado. O histórico salvo no banco não foi apagado."*
Inspeção direta em [core/conversation.py](file:///c:/Users/Pichau/Desktop/JARVIS/core/conversation.py):
- `Conversation.clear(session_id)` limpa **apenas** `self._messages` em RAM e troca `self.session_id` para um novo UUID.
- Os registros salvos na tabela SQLite `messages` e na tabela `memories` **permanecem intactos**.
- `Conversation.restore()` sempre reconstrói apenas pares completos (`user` + `assistant`), evitando histórico quebrado após reinício.
- `Conversation.context_with()` mantém ao menos a última troca completa mesmo sob orçamento apertado de tokens (`num_ctx - num_predict - 128`).
- Nenhuma migração de schema SQLite foi necessária nesta versão.

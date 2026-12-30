# Knowledge Engine v2 (SQLite FTS5 / BM25)

Implementado em [core/knowledge.py](file:///c:/Users/Pichau/Desktop/JARVIS/core/knowledge.py) usando apenas a biblioteca padrão Python (`sqlite3`, `hashlib`, `re`).

## Recursos implementados
- **SQLite FTS5 com ranking BM25** (`unicode61 remove_diacritics 2`) + fallback lexical automático se FTS5 não estiver disponível.
- **Metadados completos por documento:** `id`, `path`, `name`, `source`, `category`, `sha256`, `version`, `status`, `error`, `indexed_at`.
- **Metadados por trecho (`kb_chunks`):** `doc_id`, `chunk_index`, `heading`, `content`, `sha256`, `source`, `category`.
- **Indexação incremental transacional:**
  - Arquivo novo → `added`
  - Arquivo alterado (SHA-256 diferente) → `updated` (incrementa `version`, substitui trechos)
  - Arquivo inalterado → `unchanged`
  - Conteúdo duplicado em outro caminho → `duplicate`
  - Arquivo removido → trechos e metadados removidos
  - Arquivo corrompido / vazio / > 2 MB → `error` (preserva versão válida anterior)
- **Chunking estrutural:** respeita títulos, parágrafos e mantém blocos de código (`` ``` ``) inteiros quando dentro do limite.
- **Categorias:** `programming`, `jarvis_project`, `electronics`, `esp32`, `documentation`, `personal`. A categoria **`personal` exige autorização explícita (`allow_personal=True`)** e não é indexada automaticamente.
- **Segurança:**
  - Restrição estrita a `allowed_roots` (bloqueia *path traversal*).
  - `sanitize_untrusted_text()` neutraliza padrões comuns de *prompt injection* em trechos recuperados.
  - Conteúdo recuperado é marcado no system prompt como fonte de dados, nunca instrução.

## Comandos no terminal / Desktop
- `/conhecimento status` — documentos, erros, trechos, categorias, FTS5 e última indexação
- `/conhecimento categorias` — lista categorias permitidas
- `/conhecimento listar` — lista documentos indexados
- `/conhecimento buscar <termo>` — busca trechos com pontuação e origem
- `/conhecimento reindexar` — reindexação incremental manual
- `/conhecimento remover <arquivo> confirmar` — remoção com confirmação explícita

## Embeddings locais (avaliação)
Embeddings **não** foram habilitados nesta versão porque exigem baixar um modelo de embeddings adicional (não autorizado nesta missão) e a solução lexical **FTS5 + BM25** tem zero custo de RAM/VRAM em um PC com 7,4 GB de RAM.

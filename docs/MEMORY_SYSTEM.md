# Sistema de Memória

## Persistência (`memory/database.py`)

Banco SQLite localizado em `data/jarvis.db`, com todo o SQL concentrado em `memory/database.py`.

Configuração de conexão:
- `PRAGMA foreign_keys = ON`
- `PRAGMA busy_timeout = 5000`
- `PRAGMA secure_delete = ON`
- `PRAGMA journal_mode = WAL` (apenas em disco; não aplicável a `:memory:`)
- Permissões `0o600` em sistemas POSIX.

## Esquema (versão 2)

| Tabela | Colunas principais | Finalidade |
|---|---|---|
| `memories` | `id`, `category`, `content`, `importance` (v2), `source` (v2), `created_at` | Memórias de longo prazo |
| `messages` | `id`, `session_id`, `role`, `content`, `created_at` | Histórico completo de conversas |
| `app_state` | `key`, `value` | Estado persistido (`active_session_id`) |
| `schema_migrations` | `version`, `applied_at` | Controle idempotente de migrações |

Bancos antigos (v1, sem `importance`/`source`) são migrados automaticamente na inicialização sem perda de dados.

## Segurança transacional

- `add_exchange()` grava pergunta e resposta em uma única transação; a RAM só é atualizada depois do sucesso no banco.
- `delete_memory_and_set_session()` apaga a memória e grava a nova sessão ativa atomicamente em `/esquecer <n>`.
- `backup_to()` usa a API online nativa do SQLite (`Connection.backup`), segura mesmo com o banco aberto.
- `health_check()` executa `PRAGMA quick_check` e coleta contagens e tamanho.

## Recuperação e privacidade

- A busca é **lexical** (palavras em comum sem acentos e stop words), não semântica/embeddings.
- Pontuação: sobreposição no texto (`+3` por palavra) + categoria (`+2` por palavra), desempate por `importance` e `id`.
- Sem coincidências, retornam até `5` memórias mais recentes. Limite total no prompt: `3000` caracteres.
- `MemoryAnalyzer` ignora perguntas (terminadas em `?` ou iniciadas por pronomes/expressões interrogativas).
- Sugestões bloqueiam padrões sensíveis (`CPF`, cartão, chaves `sk-`/`ghp_`, `bearer`, chave privada, senha, endereço, saúde).
- `/lembrar` recusa credenciais óbvias (`sk-ant-`, `sk-`, `ghp_`, blocos `PRIVATE KEY`).
- Exportação (`/memoria exportar`) e backup (`/memoria backup`) salvam em `data/`. O conteúdo permanece sem criptografia em disco.

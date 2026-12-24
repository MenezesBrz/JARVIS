# J.A.R.V.I.S. V1.0

Assistente pessoal em terminal: Python + API de IA (Claude) + SQLite.

## Arquitetura
    main.py (terminal) -> core/assistant.py -> core/ai_engine.py (AIProvider)
                               |-> core/conversation.py (contexto da sessão)
                               |-> core/system_prompt.py (personalidade)
                               |-> memory/memory_manager.py -> memory/database.py
    config.py (.env)   utils/logger.py   tests/

Decisões:
- `Assistant` não usa print/input: voz (fase 2) e interface gráfica (fase 6) chamam
  `ask()` e `run_command()` sem mudar o núcleo.
- `AIProvider` isola o fornecedor. Trocar = nova classe + uma linha em `create_provider`.
- Só memoriza o que você pede com /lembrar. Previsível e fácil de auditar.
- A resposta da IA é apenas exibida, nunca executada.
- Sem streaming e sem assíncrono nesta versão, por simplicidade.

Tecnologias: `anthropic` (SDK oficial), `rich` (visual), `python-dotenv` (.env),
`sqlite3` (embutido), `pytest` (testes).

## Instalação (Windows, PowerShell)
1. Instale o Python 3.10 ou mais novo (python.org), marcando "Add Python to PATH".
2. Extraia o zip e, dentro da pasta JARVIS:

       py -m venv .venv
       .\.venv\Scripts\python.exe -m pip install -r requirements.txt
       copy .env.example .env

## Testar sem chave (grátis)
No `.env`, coloque `JARVIS_PROVIDER=simulado` e execute:

    .\.venv\Scripts\python.exe main.py

## Configurar a API
1. Crie uma conta em https://platform.claude.com, adicione créditos e gere uma chave.
   A API é cobrada por uso, à parte de uma assinatura do claude.ai.
2. Abra o `.env` (`notepad .env`), preencha `ANTHROPIC_API_KEY=` e volte para
   `JARVIS_PROVIDER=anthropic`.
3. Modelo: `claude-sonnet-5-6` (US$ 2 / US$ 10 por milhão de tokens de entrada / saída).
   `claude-haiku-5-5` é mais barato e rápido. Altere em `JARVIS_MODEL`.

## Executar
    .\.venv\Scripts\python.exe main.py

Comandos: /ajuda, /lembrar, /memorias, /esquecer, /limpar, sair.

## Testes
    .\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
    .\.venv\Scripts\python.exe -m pytest -v

Não usam internet nem chave: os testes da API usam o SDK real contra um servidor local.

Roteiro manual:
1. "Meu projeto se chama Atlas." e depois "Como se chama meu projeto?" (contexto).
2. `/lembrar meu projeto se chama Atlas`, saia, abra de novo e pergunte (memória).
3. Desligue a internet e envie algo: deve aparecer um aviso, sem fechar.
4. Coloque uma chave errada: deve avisar "Chave de API inválida".
5. Durante "Processando", use Ctrl+C: só a solicitação deve ser cancelada.

## Histórico e memória: o que persiste
| Dado | Onde fica | Volta ao reabrir? |
|---|---|---|
| Memórias (`/lembrar`) | tabela `memories` | Sim, as 50 mais recentes vão para a IA |
| Conversas | tabela `messages` | **Não.** Ficam salvas, mas não são recarregadas |
| Contexto | memória RAM | Não; envia até `JARVIS_HISTORY_LIMIT` mensagens |

- `/limpar` reinicia só o contexto. `/esquecer` apaga a memória e o contexto.
- Nenhum dos dois apaga `messages`. Para apagar tudo, feche o programa e exclua `data\jarvis.db`.
- O modo `simulado` grava no mesmo banco.
- O limite conta mensagens, não tamanho. Textos muito longos custam mais; use `/limpar`.

## Privacidade e segurança
- `.env`, banco e logs ficam **sem criptografia**. Evite pastas sincronizadas (OneDrive) ou
  compartilhadas e não envie o `.env` a ninguém. Se a chave vazar, revogue-a no console.
- O histórico recente e as memórias são enviados à API. Não guarde senhas.
- Variáveis de ambiente do Windows têm prioridade sobre o `.env`. Se uma mudança no
  `.env` não surtir efeito, verifique `ANTHROPIC_API_KEY` e `JARVIS_*` no sistema.

## Compatibilidade com o modelo
`claude-sonnet-5-6` não aceita `temperature`, `top_p`, `top_k`, desligar o raciocínio nem
pré-preencher a resposta. O código não envia nada disso. Falhas temporárias são repetidas
até 2 vezes pelo SDK, então um erro pode levar alguns minutos para aparecer.

## Próximas fases
`Assistant` e `Database` aceitam chamadas de outras threads, uma por vez. Cuidados:
- Voz: `ask()` é bloqueante e devolve Markdown; será preciso limpar o texto antes de falar.
  Não passe transcrições direto para `run_command()`, pois há comandos que apagam dados.
  O prompt diz "apenas texto" e deverá mudar.
- ESP32: módulo `devices/` separado, com lista fixa de ações, validação em Python e
  confirmação para ações sensíveis. Um dispositivo não deve esperar uma chamada da IA.
- Memória: busca por relevância em `facts_for_prompt()` e retomada de sessões.
- Interface: outra porta de entrada no lugar de `main.py`.

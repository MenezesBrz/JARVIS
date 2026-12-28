# Relatório de auditoria (28/12/2026)

## Antes
Terminal -> Assistant -> provedor de IA, memória SQLite. 78 testes passando. Os seis arquivos de `hardware/` estavam vazios e sem `__init__.py`.

## Problemas encontrados e corrigidos
| # | Problema | Correção |
|---|---|---|
| 1 | Falha ao salvar deixava a troca na RAM e não no banco (reproduzido) | grava primeiro, depois atualiza a RAM |
| 2 | `HISTORY_LIMIT` pequeno ou ímpar restaurava resposta sem pergunta (reproduzido) | só pares completos |
| 3 | Pergunta sem palavra em comum não recebia nenhuma memória (reproduzido) | usa as 5 mais recentes |
| 4 | Memórias e histórico podiam estourar o contexto de 4096 | orçamento de caracteres |
| 5 | `/limpar` e `/esquecer` podiam ficar pela metade se o banco falhasse | grava antes de mudar a RAM |
| 6 | Aviso "Posso guardar..." ia para o histórico enviado ao modelo | só aparece na tela |
| 7 | `/lembrar` igual, sem acento, dizia "Guardado" em vez de "já está" | comparação normalizada |
| 8 | Duas gravações simultâneas podiam duplicar memória | trava |
| 9 | Ollama: `error`, `done:false` e resposta toda cortada mal tratados | validação explícita |
| 10 | Prompt dizia sempre usar Ollama e tinha capacidades fixas | provedor e capacidades dinâmicos |
| 11 | `.env.example` configurava Anthropic (paga) por padrão | Ollama |
| 12 | `requirements-dev.txt` não instalava o `anthropic`: instalação limpa não rodava os testes (reproduzido) | incluído |
| 13 | README descrevia a V1.0 | reescrito |
| 14 | `.gitignore` não cobria `.venv-1` | `.venv*/` |
| 15 | Erro do banco ao criar o Assistant aparecia como traceback | tratado |

## Segurança
- Nenhum `.env`, banco, log ou chave `sk-ant-` no histórico do Git verificado.
- A resposta da IA nunca é executada; não há execução de comandos do sistema.
- O banco e o log não são criptografados.

## Não alterado / limitações
- A detecção de dados sensíveis nas sugestões é uma lista simples; não cobre tudo. `/lembrar` salva o que você digitar.
- O analisador de memória pode sugerir a partir de perguntas (ex.: "gosto de...?").
- A chave Anthropic malformada ainda bloqueia o início mesmo usando Ollama (comportamento coberto por teste existente).
- Sem streaming; `ask()` é bloqueante.
- A IA não aciona hardware. `ActionRegistry` já exige confirmação para origem `ai`, mas não há chamada de ferramentas pelo modelo.

## Verificação
| Item | Resultado |
|---|---|
| Suíte antes | 78 passaram (Python 3.12) |
| Suíte depois | 156 passaram (Python 3.12 e 3.15.0b4, Linux); nenhum teste antigo alterado |
| `main.py` com cópia do banco e Ollama **falso** | conversou e gravou; serial ausente tratada |
| Firmware | compilado para ESP32 (arduino-cli, com um substituto vazio do `ctags`); PlatformIO não executado |
| **Não testado** | Windows 11, Ollama/Qwen reais, ESP32, sensores, display, buzzer, USB e Wi-Fi físicos |

## Riscos de regressão
Mudou o que vai ao modelo (itens 3, 4, 6, 10). O esquema do banco não mudou.

## Componentes físicos
- 1 placa ESP32 de desenvolvimento e cabo USB de dados
- 1 HLK-LD2410C
- 1 sensor de temperatura: DS18B20 (+ resistor de 4,7 kΩ) ou DHT22
- 1 display OLED SSD1306 I2C 128x64 (ou outro, com código novo)
- 1 módulo de buzzer ativo
- protoboard, jumpers e fonte adequada; multímetro recomendado

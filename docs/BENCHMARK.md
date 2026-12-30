# Intelligence Benchmark (`benchmarks/`)

Framework determinístico e reprodutível para medir qualidade, alucinação, recuperação documental e desempenho real do J.A.R.V.I.S.

## Dataset versionado
- Arquivo: [benchmarks/dataset_v1.json](file:///c:/Users/Pichau/Desktop/JARVIS/benchmarks/dataset_v1.json) (`v1.0.0`, **56 perguntas**)
- Separação rígida:
  - **`development`:** 28 perguntas (ajuste/desenvolvimento)
  - **`validation`:** 28 perguntas (protegido contra ajuste específico)
- Categorias (8 perguntas cada — 4 dev / 4 val): `python`, `logic_math`, `jarvis_project`, `electronics_esp32`, `portuguese`, `retrieval`, `insufficient_evidence`.

## Métricas calculadas
- `accuracy`, `dev_accuracy`, `val_accuracy`: fração de respostas com todos os grupos obrigatórios presentes e nenhum termo proibido.
- `hallucination_rate`: fração contendo padrões proibidos/falsos definidos no dataset.
- `retrieval_recall`: fração das perguntas com fontes autorizadas em que ao menos uma fonte autorizada foi recuperada pelo Knowledge Engine.
- `citation_accuracy`: fração em que a resposta cita explicitamente uma fonte autorizada.
- `cold_start_s`: tempo da 1ª chamada (modelo carregando).
- `warm_latency_median_s` / `warm_latency_p95_s`: mediana e p95 das chamadas seguintes.
- `ttft_median_s`: mediana do tempo até o primeiro token visível (streaming).
- `tokens_per_sec_median`: mediana de `eval_count / eval_duration` reportada diretamente pelo Ollama (nunca estimada).
- `timeout_rate` e `failure_rate`.

## Como executar
```powershell
# Baseline sem RAG
.venv\Scripts\python.exe -m benchmarks.runner --models qwen2.5:3b --label baseline_no_rag --no-rag --num-predict 80

# Com Knowledge Engine (FTS5) + roteador determinístico
.venv\Scripts\python.exe -m benchmarks.runner --models qwen2.5:3b --label optimized_rag_router --use-router --num-predict 80

# Comparação entre modelos
.venv\Scripts\python.exe -m benchmarks.runner --models qwen2.5:3b qwen3.5:2b --label compare_models --use-router --num-predict 80
```
Os resultados são salvos em `benchmarks/results/` (`*.json`, `*.csv` e `latest.json` lido pelo Command Center).

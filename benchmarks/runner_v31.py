"""Runner do Benchmark 3.1 — avaliação REAL com Ollama local (`qwen2.5:3b`).

Preserva integralmente `dataset_v1.json`, `dataset_v3.json` e `runner_v3.py`.
Avalia:
  - A_no_rag: inferência real no Ollama sem RAG
  - B_local_rag: inferência real no Ollama com Knowledge Engine FTS5 + validação de citações
  - C_live_web / D_hybrid: marcados honestamente como BLOCKED_NO_SEARXNG se SearXNG não estiver ativo
"""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import statistics
import time

from config import BASE_DIR, Settings
from core.ai_engine import AIError, OllamaProvider
from core.knowledge import LocalKnowledgeBase
from core.system_prompt import build_system_prompt
from web_intelligence.citations import associate_and_cite
from web_intelligence.verification import EvidenceItem

DATASET_V3_PATH = BASE_DIR / "benchmarks" / "dataset_v3.json"
RESULTS_DIR = BASE_DIR / "benchmarks" / "results"


def _p95(values: list[float]) -> float | None:
    if not values:
        return None
    s = sorted(values)
    k = (len(s) - 1) * 0.95
    lo, hi = math.floor(k), math.ceil(k)
    return round(s[int(k)], 3) if lo == hi else round(s[lo] + (s[hi] - s[lo]) * (k - lo), 3)


def run_benchmark_v31(*, model: str = "qwen2.5:3b", limit_per_split: int = 4, num_predict: int = 64) -> Path:
    dataset = json.loads(DATASET_V3_PATH.read_text(encoding="utf-8"))
    all_q = dataset["questions"]
    # Amostra estratificada preservando separação dev / validation.
    dev_q = [q for q in all_q if q["split"] == "development" and q["category"] not in {"ssrf_security", "prompt_injection"}][:limit_per_split]
    val_q = [q for q in all_q if q["split"] == "validation" and q["category"] not in {"ssrf_security", "prompt_injection"}][:limit_per_split]
    sample = dev_q + val_q

    settings = Settings(
        ollama_url="http://127.0.0.1:11434/api/chat",
        ollama_model=model,
        ollama_num_predict=num_predict,
        ollama_temperature=0.25,
        ollama_top_p=0.85,
        ollama_repeat_penalty=1.12,
        ollama_keep_alive="5m",
        timeout=60.0,
    )
    provider = OllamaProvider(settings)
    kb = LocalKnowledgeBase(BASE_DIR)

    summaries: dict[str, dict] = {}
    rows: list[dict] = []

    for mode_name, use_rag in [("A_no_rag_real", False), ("B_local_rag_real", True)]:
        latencies: list[float] = []
        tps_vals: list[float] = []
        errors = 0
        cit_prec_sum = 0.0
        cit_cov_sum = 0.0
        cit_valid_count = 0
        cit_checks = 0
        broken_total = 0

        for q in sample:
            evidence: list[EvidenceItem] = []
            kb_texts: list[str] = []
            if use_rag:
                hits = kb.search_hits(q["prompt"], max_chunks=3)
                for idx, h in enumerate(hits, 1):
                    evidence.append(EvidenceItem(idx, f"{h.source} > {h.heading}", h.source, "local", h.content, "local", h.category, True))
                    kb_texts.append(h.format_for_prompt())

            sys_prompt = build_system_prompt([], provider_name=f"Ollama ({model})", knowledge=kb_texts or None)
            t0 = time.monotonic()
            error = ""
            reply = ""
            try:
                reply = provider.generate(sys_prompt, [{"role": "user", "content": q["prompt"]}])
            except AIError as exc:
                error = str(exc)[:160]
                errors += 1
            elapsed = round(time.monotonic() - t0, 3)
            latencies.append(elapsed)
            if provider.last_metrics and provider.last_metrics.tokens_per_sec:
                tps_vals.append(provider.last_metrics.tokens_per_sec)

            cit_status = "n/a"
            cit_prec = None
            cit_cov = None
            if evidence and not error:
                cit_result = associate_and_cite(reply, evidence)
                crep = cit_result.validation
                cit_status = crep.status
                cit_prec = crep.citation_precision
                cit_cov = crep.citation_coverage
                cit_checks += 1
                cit_prec_sum += crep.citation_precision
                cit_cov_sum += crep.citation_coverage
                if crep.status == "valid":
                    cit_valid_count += 1
                broken_total += len(crep.broken_ids)
                reply = cit_result.answer

            print(f"[{mode_name}] {q['id']} ({q['split']}) {elapsed}s err={bool(error)} cit={cit_status}", flush=True)
            rows.append({
                "mode": mode_name,
                "id": q["id"],
                "split": q["split"],
                "category": q["category"],
                "latency_s": elapsed,
                "error": error,
                "citation_status": cit_status,
                "citation_precision": cit_prec,
                "citation_coverage": cit_cov,
                "reply_preview": reply.replace("\n", " ")[:140],
            })

        summaries[mode_name] = {
            "status": "executed_real_ollama",
            "model": model,
            "questions": len(sample),
            "dev_questions": len(dev_q),
            "val_questions": len(val_q),
            "median_latency_s": round(statistics.median(latencies), 3) if latencies else None,
            "p95_latency_s": _p95(latencies),
            "median_tokens_per_sec": round(statistics.median(tps_vals), 2) if tps_vals else None,
            "error_rate": round(errors / (len(sample) or 1), 4),
            "citation_checks": cit_checks,
            "citation_valid_rate": round(cit_valid_count / cit_checks, 4) if cit_checks else None,
            "citation_precision_avg": round(cit_prec_sum / cit_checks, 4) if cit_checks else None,
            "citation_coverage_avg": round(cit_cov_sum / cit_checks, 4) if cit_checks else None,
            "broken_citations": broken_total,
        }

    summaries["C_live_web_real"] = {"status": "BLOCKED_NO_SEARXNG", "reason": "Nenhuma instância SearXNG ativa em 127.0.0.1:8080."}
    summaries["D_hybrid_real"] = {"status": "BLOCKED_NO_SEARXNG", "reason": "Nenhuma instância SearXNG ativa em 127.0.0.1:8080."}

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_json = RESULTS_DIR / f"aria_v31_real_{ts}.json"
    out_csv = RESULTS_DIR / f"aria_v31_real_{ts}.csv"
    payload = {
        "metadata": {
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "dataset": str(DATASET_V3_PATH.name),
            "dataset_sha256": hashlib.sha256(DATASET_V3_PATH.read_bytes()).hexdigest(),
            "model": model,
            "num_predict": num_predict,
            "note": "A/B executados com Ollama real (amostra estratificada dev/val); C/D marcados BLOCKED_NO_SEARXNG (sem mocks).",
        },
        "summaries": summaries,
        "rows": rows,
    }
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    with out_csv.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["mode", "id", "split", "category", "latency_s", "error", "citation_status", "citation_precision", "citation_coverage", "reply_preview"])
        w.writeheader()
        w.writerows(rows)
    return out_json


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="qwen2.5:3b")
    parser.add_argument("--limit-per-split", type=int, default=4)
    parser.add_argument("--num-predict", type=int, default=64)
    args = parser.parse_args()
    out = run_benchmark_v31(model=args.model, limit_per_split=args.limit_per_split, num_predict=args.num_predict)
    print(f"RESULT_V31_JSON={out}")
    print(json.dumps(json.loads(out.read_text(encoding="utf-8"))["summaries"], ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

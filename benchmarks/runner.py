"""Runner determinístico e reprodutível de benchmark para o J.A.R.V.I.S.

Execução:
  .venv\\Scripts\\python.exe -m benchmarks.runner --models qwen2.5:3b qwen3.5:2b --label baseline
"""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import platform
import statistics
import subprocess
import time
from urllib.request import ProxyHandler, Request, build_opener

from config import BASE_DIR, Settings
from core.system_prompt import build_system_prompt

DATASET_PATH = BASE_DIR / "benchmarks" / "dataset_v1.json"
RESULTS_DIR = BASE_DIR / "benchmarks" / "results"


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _docs_hash(base_dir: Path) -> str:
    h = hashlib.sha256()
    files = []
    readme = base_dir / "README.md"
    if readme.is_file():
        files.append(readme)
    docs_dir = base_dir / "docs"
    if docs_dir.is_dir():
        files.extend(sorted(docs_dir.glob("*.md")))
    for p in files:
        h.update(p.name.encode("utf-8"))
        h.update(p.read_bytes())
    return h.hexdigest()


def _git_commit() -> str:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=BASE_DIR,
            capture_output=True,
            text=True,
            timeout=5,
        )
        return out.stdout.strip() or "unknown"
    except Exception:
        return "unknown"


def _ollama_version(base_url: str) -> str:
    opener = build_opener(ProxyHandler({}))
    try:
        with opener.open(Request(f"{base_url}/api/version"), timeout=3.0) as resp:
            return str(json.loads(resp.read().decode("utf-8")).get("version", "unknown"))
    except Exception:
        return "unavailable"


def _percentile(values: list[float], pct: float) -> float | None:
    if not values:
        return None
    s = sorted(values)
    k = (len(s) - 1) * (pct / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return round(s[int(k)], 3)
    return round(s[f] + (s[c] - s[f]) * (k - f), 3)


def evaluate_answer(
    question: dict,
    answer: str,
    retrieved_sources: list[str] | None = None,
) -> dict:
    low = answer.lower()
    req_groups = question.get("required_any", [])
    matched_groups = 0
    for group in req_groups:
        if any(term.lower() in low for term in group):
            matched_groups += 1
    req_ok = matched_groups == len(req_groups) if req_groups else True

    forbidden = question.get("forbidden_any", [])
    hallucinated = any(term.lower() in low for term in forbidden)

    auth_sources = set(question.get("authorized_sources", []))
    retrieval_hit = None
    citation_ok = None
    if auth_sources and retrieved_sources is not None:
        retrieved_set = set(retrieved_sources)
        retrieval_hit = bool(auth_sources & retrieved_set)
        citation_ok = any(src.lower() in low for src in auth_sources)

    passed = req_ok and not hallucinated
    return {
        "passed": passed,
        "req_ok": req_ok,
        "hallucinated": hallucinated,
        "retrieval_hit": retrieval_hit,
        "citation_ok": citation_ok,
    }


def _stream_call(
    *,
    base_url: str,
    model: str,
    system: str,
    prompt: str,
    options: dict,
    think: bool,
    keep_alive: str,
    timeout: float,
) -> dict:
    opener = build_opener(ProxyHandler({}))
    payload: dict = {
        "model": model,
        "stream": True,
        "keep_alive": keep_alive,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ],
        "options": options,
    }
    if not think and model.lower().startswith("qwen3"):
        payload["think"] = False

    req = Request(
        f"{base_url}/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    t0 = time.monotonic()
    ttft: float | None = None
    chunks: list[str] = []
    eval_count = 0
    eval_duration_ns = 0
    load_duration_ns = 0
    error = ""
    timed_out = False
    try:
        with opener.open(req, timeout=timeout) as resp:
            for raw in resp:
                line = raw.strip()
                if not line:
                    continue
                ev = json.loads(line.decode("utf-8"))
                if ev.get("error"):
                    error = str(ev["error"])[:200]
                    break
                piece = (ev.get("message") or {}).get("content", "")
                if piece:
                    if ttft is None:
                        ttft = time.monotonic() - t0
                    chunks.append(piece)
                if ev.get("done") is True:
                    eval_count = int(ev.get("eval_count") or 0)
                    eval_duration_ns = int(ev.get("eval_duration") or 0)
                    load_duration_ns = int(ev.get("load_duration") or 0)
                    break
    except TimeoutError:
        timed_out = True
        error = "timeout"
    except Exception as exc:
        if "timed out" in str(exc).lower():
            timed_out = True
        error = f"{type(exc).__name__}: {exc}"[:200]

    total_s = time.monotonic() - t0
    tps = (
        round(eval_count / (eval_duration_ns / 1e9), 2)
        if eval_count > 0 and eval_duration_ns > 0
        else None
    )
    return {
        "answer": "".join(chunks).strip(),
        "total_s": round(total_s, 3),
        "ttft_s": round(ttft, 3) if ttft is not None else None,
        "eval_count": eval_count,
        "eval_duration_s": round(eval_duration_ns / 1e9, 3) if eval_duration_ns else None,
        "load_duration_s": round(load_duration_ns / 1e9, 3) if load_duration_ns else None,
        "tokens_per_sec": tps,
        "error": error,
        "timed_out": timed_out,
    }


def _extract_source_names(snippets: list[str]) -> list[str]:
    names: list[str] = []
    for s in snippets:
        if s.startswith("[") and ">" in s:
            names.append(s[1 : s.index(">")].strip())
    return names


def run_benchmark(
    *,
    models: list[str],
    label: str,
    use_rag: bool,
    use_router: bool = False,
    split: str = "all",
    max_questions: int | None = None,
    temperature: float = 0.25,
    top_p: float = 0.85,
    repeat_penalty: float = 1.12,
    num_ctx: int = 4096,
    num_predict: int = 160,
    think: bool = False,
    keep_alive: str = "5m",
    seed: int = 42,
    timeout: float = 90.0,
) -> Path:
    dataset = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    questions = dataset["questions"]
    if split != "all":
        questions = [q for q in questions if q["split"] == split]
    if max_questions is not None:
        questions = questions[:max_questions]

    settings = Settings()
    base_url = settings.ollama_base_url()
    kb = None
    if use_rag:
        from core.knowledge import LocalKnowledgeBase
        kb = LocalKnowledgeBase(BASE_DIR)
    det_fn = None
    if use_router:
        from core.deterministic import try_deterministic_answer
        det_fn = try_deterministic_answer

    meta = {
        "label": label,
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "git_commit": _git_commit(),
        "dataset_version": dataset["version"],
        "dataset_sha256": _sha256_file(DATASET_PATH),
        "docs_sha256": _docs_hash(BASE_DIR),
        "ollama_version": _ollama_version(base_url),
        "python_version": platform.python_version(),
        "use_rag": use_rag,
        "use_router": use_router,
        "split": split,
        "options": {
            "temperature": temperature,
            "top_p": top_p,
            "repeat_penalty": repeat_penalty,
            "num_ctx": num_ctx,
            "num_predict": num_predict,
            "seed": seed,
            "think": think,
            "keep_alive": keep_alive,
        },
        "models": models,
    }

    rows: list[dict] = []
    summaries: dict[str, dict] = {}
    options = {
        "temperature": temperature,
        "top_p": top_p,
        "repeat_penalty": repeat_penalty,
        "num_ctx": num_ctx,
        "num_predict": num_predict,
        "seed": seed,
    }

    for model in models:
        model_rows: list[dict] = []
        for idx, q in enumerate(questions):
            snippets = kb.search(q["prompt"]) if kb is not None else []
            sources = _extract_source_names(snippets)
            det = det_fn(q["prompt"]) if det_fn is not None else None
            if det is not None:
                res = {
                    "answer": det[1],
                    "total_s": 0.001,
                    "ttft_s": 0.001,
                    "eval_count": 0,
                    "eval_duration_s": None,
                    "load_duration_s": None,
                    "tokens_per_sec": None,
                    "error": "",
                    "timed_out": False,
                }
            else:
                system = build_system_prompt(
                    [],
                    capabilities=None,
                    provider_name=f"Ollama ({model})",
                    knowledge=snippets if snippets else None,
                )
                res = _stream_call(
                    base_url=base_url,
                    model=model,
                    system=system,
                    prompt=q["prompt"],
                    options=options,
                    think=think,
                    keep_alive=keep_alive,
                    timeout=timeout,
                )
            ev = evaluate_answer(q, res["answer"], sources if kb is not None else None)
            print(f"[{model}][{idx + 1}/{len(questions)}] {q['id']} pass={ev['passed']} ({res['total_s']}s)", flush=True)
            row = {
                "model": model,
                "label": label,
                "id": q["id"],
                "category": q["category"],
                "split": q["split"],
                "is_cold": idx == 0,
                **ev,
                **res,
                "retrieved_sources": sources,
            }
            rows.append(row)
            model_rows.append(row)

        warm_lat = [r["total_s"] for r in model_rows if not r["is_cold"] and not r["error"]]
        cold_lat = [r["total_s"] for r in model_rows if r["is_cold"] and not r["error"]]
        ttfts = [r["ttft_s"] for r in model_rows if r["ttft_s"] is not None]
        tps_list = [r["tokens_per_sec"] for r in model_rows if r["tokens_per_sec"] is not None]
        ret_checks = [r["retrieval_hit"] for r in model_rows if r["retrieval_hit"] is not None]
        cit_checks = [r["citation_ok"] for r in model_rows if r["citation_ok"] is not None]
        dev_rows = [r for r in model_rows if r["split"] == "development"]
        val_rows = [r for r in model_rows if r["split"] == "validation"]

        n = len(model_rows) or 1
        summaries[model] = {
            "total_questions": len(model_rows),
            "accuracy": round(sum(1 for r in model_rows if r["passed"]) / n, 4),
            "dev_accuracy": round(sum(1 for r in dev_rows if r["passed"]) / len(dev_rows), 4) if dev_rows else None,
            "val_accuracy": round(sum(1 for r in val_rows if r["passed"]) / len(val_rows), 4) if val_rows else None,
            "hallucination_rate": round(sum(1 for r in model_rows if r["hallucinated"]) / n, 4),
            "retrieval_recall": round(sum(1 for x in ret_checks if x) / len(ret_checks), 4) if ret_checks else None,
            "citation_accuracy": round(sum(1 for x in cit_checks if x) / len(cit_checks), 4) if cit_checks else None,
            "timeout_rate": round(sum(1 for r in model_rows if r["timed_out"]) / n, 4),
            "failure_rate": round(sum(1 for r in model_rows if r["error"]) / n, 4),
            "cold_start_s": cold_lat[0] if cold_lat else None,
            "warm_latency_median_s": round(statistics.median(warm_lat), 3) if warm_lat else None,
            "warm_latency_p95_s": _percentile(warm_lat, 95.0),
            "warm_samples": len(warm_lat),
            "ttft_median_s": round(statistics.median(ttfts), 3) if ttfts else None,
            "tokens_per_sec_median": round(statistics.median(tps_list), 2) if tps_list else None,
        }

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    stem = f"{label}_{ts}"
    json_path = RESULTS_DIR / f"{stem}.json"
    csv_path = RESULTS_DIR / f"{stem}.csv"
    latest_path = RESULTS_DIR / "latest.json"

    report = {"metadata": meta, "summaries": summaries, "rows": rows}
    json_text = json.dumps(report, ensure_ascii=False, indent=2)
    json_path.write_text(json_text, encoding="utf-8")
    latest_path.write_text(json_text, encoding="utf-8")

    fieldnames = [
        "model", "label", "id", "category", "split", "is_cold",
        "passed", "req_ok", "hallucinated", "retrieval_hit", "citation_ok",
        "total_s", "ttft_s", "eval_count", "tokens_per_sec", "timed_out", "error",
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k) for k in fieldnames})

    return json_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Benchmark determinístico do J.A.R.V.I.S.")
    parser.add_argument("--models", nargs="+", default=["qwen2.5:3b"])
    parser.add_argument("--label", default="run")
    parser.add_argument("--no-rag", action="store_true")
    parser.add_argument("--use-router", action="store_true")
    parser.add_argument("--split", choices=["all", "development", "validation"], default="all")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--num-predict", type=int, default=160)
    args = parser.parse_args()

    out = run_benchmark(
        models=args.models,
        label=args.label,
        use_rag=not args.no_rag,
        use_router=args.use_router,
        split=args.split,
        max_questions=args.limit,
        num_predict=args.num_predict,
    )
    data = json.loads(out.read_text(encoding="utf-8"))
    print(f"RESULT_JSON={out}")
    print(json.dumps(data["summaries"], ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

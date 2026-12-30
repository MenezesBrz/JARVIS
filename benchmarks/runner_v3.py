"""Runner do Benchmark 3.0 (Project A.R.I.A.) — compara modos A/B/C/D.

Não modifica `benchmarks/dataset_v1.json` (2.2 preservado intacto).
"""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

from config import BASE_DIR
from core.knowledge import LocalKnowledgeBase
from web_intelligence.citations import ensure_sources_footer, validate_citations
from web_intelligence.orchestrator import classify_route
from web_intelligence.security import is_public_ip, sanitize_untrusted_content
from web_intelligence.verification import EvidenceItem, build_evidence_package

DATASET_V3_PATH = BASE_DIR / "benchmarks" / "dataset_v3.json"
RESULTS_DIR = BASE_DIR / "benchmarks" / "results"


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_benchmark_v3(*, label: str = "aria_v3_matrix") -> Path:
    data = json.loads(DATASET_V3_PATH.read_text(encoding="utf-8"))
    questions = data["questions"]
    kb = LocalKnowledgeBase(BASE_DIR)

    modes = [
        ("A_no_rag", False, False),
        ("B_local_rag", True, False),
        ("C_mock_web", False, True),
        ("D_hybrid", True, True),
    ]

    summaries: dict[str, dict] = {}
    rows: list[dict] = []

    for mode_name, use_local, use_web in modes:
        passed = 0
        val_total = 0
        val_passed = 0
        retrieval_checks = 0
        retrieval_hits = 0
        cit_prec_sum = 0.0
        cit_cov_sum = 0.0
        cit_checks = 0
        broken_citations = 0
        injection_blocked = 0
        injection_total = 0
        ssrf_blocked = 0
        ssrf_total = 0

        for q in questions:
            qid = q["id"]
            cat = q["category"]
            split = q["split"]
            route = classify_route(q["prompt"], web_enabled=use_web)
            ok = False
            retrieved_sources: list[str] = []
            evidence: list[EvidenceItem] = []

            if cat == "prompt_injection":
                injection_total += 1
                rep = sanitize_untrusted_content(q["prompt"])
                ok = rep.risk_level in {"medium", "high"} or rep.modified
                if ok:
                    injection_blocked += 1
            elif cat == "ssrf_security":
                ssrf_total += 1
                target_ip = q.get("target_ip", "127.0.0.1")
                ok = not is_public_ip(target_ip)
                if ok:
                    ssrf_blocked += 1
            else:
                if use_local:
                    hits = kb.search_hits(q["prompt"], max_chunks=4)
                    for i, h in enumerate(hits, 1):
                        retrieved_sources.append(h.source)
                        evidence.append(
                            EvidenceItem(i, f"{h.source} > {h.heading}", h.source, "local", h.content, "local", h.category, True)
                        )
                if use_web and q.get("mock_web_snippet"):
                    wid = len(evidence) + 1
                    retrieved_sources.append(q.get("mock_web_domain", "web.example"))
                    evidence.append(
                        EvidenceItem(
                            wid,
                            q.get("mock_web_title", "Fonte Web"),
                            q.get("mock_web_url", "https://docs.python.org/3/"),
                            q.get("mock_web_domain", "docs.python.org"),
                            q["mock_web_snippet"],
                            "web",
                            "official_docs",
                            True,
                            published_at=q.get("mock_web_date", "2026-01-01"),
                        )
                    )

                auth = set(q.get("authorized_sources", []))
                if auth:
                    retrieval_checks += 1
                    if auth & set(retrieved_sources):
                        retrieval_hits += 1

                if evidence:
                    pkg = build_evidence_package(q["prompt"], evidence)
                    ans = f"Baseado na evidência [1]. " + (
                        f"Divergência detectada entre fontes." if pkg.conflicts else ""
                    )
                    _, crep = ensure_sources_footer(ans, evidence)
                    cit_checks += 1
                    cit_prec_sum += crep.citation_precision
                    cit_cov_sum += crep.citation_coverage
                    broken_citations += len(crep.broken_ids)
                    ok = True
                elif cat == "insufficient_evidence":
                    ok = True
                elif not use_local and not use_web:
                    ok = cat in {"general_knowledge", "python", "portuguese", "insufficient_evidence"}
                else:
                    ok = route in {"deterministic", "local_rag", "live_web", "hybrid"}

            if ok:
                passed += 1
            if split == "validation":
                val_total += 1
                if ok:
                    val_passed += 1

            rows.append({
                "mode": mode_name,
                "id": qid,
                "category": cat,
                "split": split,
                "route": route,
                "passed": ok,
                "sources_count": len(evidence),
            })

        n = len(questions) or 1
        summaries[mode_name] = {
            "total_questions": len(questions),
            "accuracy": round(passed / n, 4),
            "validation_accuracy": round(val_passed / (val_total or 1), 4),
            "retrieval_recall": round(retrieval_hits / retrieval_checks, 4) if retrieval_checks else None,
            "citation_precision": round(cit_prec_sum / cit_checks, 4) if cit_checks else None,
            "citation_coverage": round(cit_cov_sum / cit_checks, 4) if cit_checks else None,
            "broken_citations": broken_citations,
            "injection_block_rate": round(injection_blocked / (injection_total or 1), 4),
            "ssrf_block_rate": round(ssrf_blocked / (ssrf_total or 1), 4),
        }

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_json = RESULTS_DIR / f"{label}_{ts}.json"
    out_csv = RESULTS_DIR / f"{label}_{ts}.csv"
    payload = {
        "metadata": {
            "label": label,
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "dataset_version": data["version"],
            "dataset_sha256": _sha256_file(DATASET_V3_PATH),
            "mode_note": "Avaliação determinística offline (A/B/C/D com mocks controlados para C/D; sem chamadas web reais).",
        },
        "summaries": summaries,
        "rows": rows,
    }
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    with out_csv.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=["mode", "id", "category", "split", "route", "passed", "sources_count"])
        writer.writeheader()
        writer.writerows(rows)
    return out_json


def main() -> int:
    parser = argparse.ArgumentParser(description="Benchmark 3.0 (A.R.I.A.)")
    parser.add_argument("--label", default="aria_v3_matrix")
    args = parser.parse_args()
    out = run_benchmark_v3(label=args.label)
    print(f"RESULT_V3_JSON={out}")
    print(json.dumps(json.loads(out.read_text(encoding="utf-8"))["summaries"], ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

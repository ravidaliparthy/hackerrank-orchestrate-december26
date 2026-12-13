"""Full-dataset programmatic + trace-based + LLM-as-judge evaluator and report generator."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Dict, List, Optional

CODE_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = CODE_DIR.parent
if str(CODE_DIR) not in sys.path:
    sys.path.insert(0, str(CODE_DIR))

from llm_client import LLMClient
from tools.ab_tools import get_ab_tests
from tools.db import load_requests
from tools.validator import validate_plan

CREATIVE_KEYWORDS = (
    "creative",
    "copy",
    "headline",
    "cta",
    "image",
    "still",
    "video",
    "opening",
    "timestamp",
    "scene",
    "frame",
    "visual",
)


def _needs_creative_inspection(question: str) -> bool:
    q = question.lower()
    return any(k in q for k in CREATIVE_KEYWORDS)


def _needs_test_proposal(question: str) -> bool:
    q = question.lower()
    return any(
        k in q
        for k in (
            "propose",
            "a/b",
            "follow-up test",
            "future test",
            "opening-shot test",
            "opening edit",
            "experiment",
            "controlled test",
            "testable",
            "copy test",
            "delivery-message test",
        )
    )


def evaluate_case(
    case_id: str,
    row: Dict[str, str],
    req: Dict[str, Any],
    trace: Optional[Dict[str, Any]],
    use_sample: bool,
) -> Dict[str, Any]:
    """Run all programmatic and trace-based checks on a single case."""
    failures: List[str] = []

    try:
        plan = {
            "allocations_json": json.loads(row["allocations_json"]),
            "unallocated_budget_usd": float(row["unallocated_budget_usd"]),
            "decision_metrics_json": json.loads(row["decision_metrics_json"]),
            "creative_recommendations_json": json.loads(row["creative_recommendations_json"]),
            "comparisons_json": json.loads(row["comparisons_json"]),
            "evidence_refs_json": json.loads(row["evidence_refs_json"]),
            "rationale": row["rationale"],
        }
    except Exception as e:
        return {
            "case_id": case_id,
            "pass": False,
            "failures": [f"json_parse_error: {e}"],
            "trace_ok": False,
        }

    val = validate_plan(case_id, plan, use_sample=use_sample)
    if not val["valid"]:
        for err in val["errors"]:
            failures.append(f"validator: {err}")

    # Check pending vs zero in decision_metrics_json
    for dm in plan.get("decision_metrics_json", []):
        if isinstance(dm, dict):
            for mkey in ("primary", "secondary"):
                m = dm.get(mkey) or {}
                if isinstance(m, dict) and m.get("status") == "pending" and m.get("value") is not None:
                    failures.append(f"pending_not_null: {mkey} pending but value={m.get('value')}")

    # Independent A/B check
    ab_data = get_ab_tests(case_id, req["as_of"], req.get("success_event"), req.get("secondary_metric"))
    expected_ab_ids = {t["comparison_id"] for t in ab_data.get("ab_tests", [])}
    reported_ab_ids = {
        c.get("comparison_id")
        for c in plan.get("comparisons_json", [])
        if isinstance(c, dict) and c.get("status") == "analyzed"
    }
    if expected_ab_ids and not (expected_ab_ids & reported_ab_ids):
        failures.append(f"missing_analyzed_ab_test: expected {sorted(expected_ab_ids)}")

    if _needs_test_proposal(req["question"]):
        has_proposed = any(
            isinstance(c, dict) and c.get("status") == "proposed"
            for c in plan.get("comparisons_json", [])
        )
        if not has_proposed:
            failures.append("missing_proposed_test")

    # Trace-based checks
    trace_ok = True
    if trace is None:
        trace_ok = False
        failures.append("missing_trace")
    else:
        tools_called = [tc.get("tool") for tc in trace.get("tool_calls", [])]
        if "get_brief" not in tools_called:
            trace_ok = False
            failures.append("trace_missing_get_brief")
        if "list_eligible_scopes" not in tools_called:
            trace_ok = False
            failures.append("trace_missing_list_eligible_scopes")
        if _needs_creative_inspection(req["question"]):
            if not any(t in tools_called for t in ("get_creative", "get_video_segments", "inspect_media")):
                trace_ok = False
                failures.append("trace_missing_creative_inspection")

    return {
        "case_id": case_id,
        "pass": len(failures) == 0,
        "failures": failures,
        "trace_ok": trace_ok,
    }


def run_llm_judge(
    case_id: str,
    req: Dict[str, Any],
    trace: Dict[str, Any],
    judge_client: LLMClient,
) -> Dict[str, Any]:
    """Run LLM-as-judge rubric on a single case trace."""
    judge_prompt = (CODE_DIR / "prompts" / "judge.md").read_text(encoding="utf-8")
    compact_tools = [
        {"tool": tc["tool"], "args": tc["args"], "result_preview": str(tc["result"])[:600]}
        for tc in trace.get("tool_calls", [])
    ]
    payload = {
        "request": req,
        "retrieved_tools": compact_tools,
        "final_plan": trace.get("plan"),
    }
    msg, _ = judge_client.chat(
        messages=[
            {"role": "system", "content": judge_prompt},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
        ],
        temperature=0.0,
    )
    txt = (msg.get("content") or "").strip()
    try:
        if txt.startswith("```"):
            txt = txt.strip("`").lstrip("json").strip()
        return json.loads(txt)
    except Exception:
        return {"overall_pass": False, "raw": txt[:200]}


def write_usage_report(traces: List[Dict[str, Any]], num_requests: int, out_path: Path) -> None:
    """Generate evaluation/usage_report.md from real trace telemetry."""
    by_model: Dict[str, Dict[str, Any]] = {}
    by_stage: Dict[str, Dict[str, Any]] = {}
    total_calls = 0
    total_cache_hits = 0
    total_retries = 0
    total_in = 0
    total_out = 0
    total_cost = 0.0
    latencies: List[float] = []

    for tr in traces:
        latencies.append(float(tr.get("latency_ms") or 0.0))
        prov = tr.get("provider", "unknown")
        for c in tr.get("usage_calls", []):
            m = c.get("model", tr.get("model", "unknown"))
            st = c.get("stage", "agent")
            cached = bool(c.get("cached"))
            in_t = int(c.get("input_tokens") or 0)
            out_t = int(c.get("output_tokens") or 0)
            cost = float(c.get("cost_usd") or 0.0)
            ret = int(c.get("retries") or 0)

            total_calls += 1
            if cached:
                total_cache_hits += 1
            total_retries += ret
            total_in += in_t
            total_out += out_t
            total_cost += cost

            bm = by_model.setdefault(
                f"{prov} / {m}",
                {"calls": 0, "cache_hits": 0, "in": 0, "out": 0, "cost": 0.0},
            )
            bm["calls"] += 1
            if cached:
                bm["cache_hits"] += 1
            bm["in"] += in_t
            bm["out"] += out_t
            bm["cost"] += cost

            bs = by_stage.setdefault(st, {"calls": 0, "in": 0, "out": 0, "cost": 0.0})
            bs["calls"] += 1
            bs["in"] += in_t
            bs["out"] += out_t
            bs["cost"] += cost

    total_tokens = total_in + total_out
    avg_tok = round(total_tokens / max(1, num_requests), 1)
    avg_cost = round(total_cost / max(1, num_requests), 6)
    avg_lat = round(sum(latencies) / max(1, len(latencies)), 1)
    cache_rate = round(100.0 * total_cache_hits / max(1, total_calls), 2)

    lines = [
        "# Token Usage and Cost Report",
        "",
        f"- **Scored requests**: {num_requests}",
        f"- **Traces analyzed**: {len(traces)}",
        f"- **Total model calls**: {total_calls} (cache hits: {total_cache_hits}, {cache_rate}%)",
        f"- **Total retries**: {total_retries}",
        f"- **Total input tokens**: {total_in:,}",
        f"- **Total output tokens**: {total_out:,}",
        f"- **Total tokens**: {total_tokens:,} (avg {avg_tok:,} / request)",
        f"- **Estimated total cost (USD)**: \${total_cost:.4f} (avg \${avg_cost:.6f} / request)",
        f"- **Average case latency**: {avg_lat} ms",
        "",
        "## Per-Model Breakdown",
        "",
        "| Provider / Model | Calls | Cache Hits | Input Tokens | Output Tokens | Est. Cost (USD) |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for k, v in sorted(by_model.items()):
        lines.append(
            f"| {k} | {v['calls']} | {v['cache_hits']} | {v['in']:,} | {v['out']:,} | \${v['cost']:.4f} |"
        )

    lines.extend(
        [
            "",
            "## Per-Stage Breakdown",
            "",
            "| Stage | Calls | Input Tokens | Output Tokens | Est. Cost (USD) |",
            "| --- | ---: | ---: | ---: | ---: |",
        ]
    )
    for k, v in sorted(by_stage.items()):
        lines.append(
            f"| {k} | {v['calls']} | {v['in']:,} | {v['out']:,} | \${v['cost']:.4f} |"
        )

    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate agent output.csv and traces.")
    parser.add_argument("--sample", action="store_true", help="Evaluate against sample_marketing_requests.csv")
    parser.add_argument("--csv", type=str, default=str(REPO_ROOT / "output.csv"), help="Path to output CSV")
    parser.add_argument("--judge", action="store_true", help="Run LLM-as-judge rubric")
    parser.add_argument("--judge-limit", type=int, default=100, help="Max cases for LLM-as-judge")
    parser.add_argument("--judge-model", type=str, default=None, help="Judge model override")
    args = parser.parse_args()

    requests = load_requests(use_sample=args.sample)
    csv_path = Path(args.csv)
    if not csv_path.exists():
        print(f"CSV not found: {csv_path}", file=sys.stderr)
        sys.exit(1)

    with open(csv_path, "r", encoding="utf-8") as f:
        csv_rows = {r["case_id"]: r for r in csv.DictReader(f)}

    traces_dir = CODE_DIR / "traces"
    traces_list: List[Dict[str, Any]] = []
    verdicts: List[Dict[str, Any]] = []
    failure_cats: Counter = Counter()
    failure_examples: Dict[str, List[str]] = {}

    for cid, req in requests.items():
        row = csv_rows.get(cid)
        t_path = traces_dir / f"{cid}.json"
        trace = json.loads(t_path.read_text(encoding="utf-8")) if t_path.exists() else None
        if trace:
            traces_list.append(trace)
        if row is None:
            v = {"case_id": cid, "pass": False, "failures": ["missing_from_output_csv"], "trace_ok": False}
        else:
            v = evaluate_case(cid, row, req, trace, use_sample=args.sample)
        verdicts.append(v)
        for f_msg in v["failures"]:
            cat = f_msg.split(":", 1)[0]
            failure_cats[cat] += 1
            failure_examples.setdefault(cat, [])
            if len(failure_examples[cat]) < 3 and cid not in failure_examples[cat]:
                failure_examples[cat].append(cid)

    judge_results: Dict[str, Dict[str, Any]] = {}
    if args.judge and traces_list:
        judge_client = LLMClient(model=args.judge_model)
        subset = [tr for tr in traces_list if tr["case_id"] in requests][: args.judge_limit]
        with ThreadPoolExecutor(max_workers=8) as pool:
            futs = {
                pool.submit(run_llm_judge, tr["case_id"], requests[tr["case_id"]], tr, judge_client): tr["case_id"]
                for tr in subset
            }
            for fut in as_completed(futs):
                cid = futs[fut]
                judge_results[cid] = fut.result()

    passed = sum(1 for v in verdicts if v["pass"])
    total = len(verdicts)
    pass_rate = round(100.0 * passed / max(1, total), 2)

    eval_lines = [
        "# Evaluation Report",
        "",
        "## Method",
        "",
        "- **Programmatic checks**: JSON schema, budget reconciliation, scope eligibility, scope & ad_limit caps, peer-ad exclusion, secondary-limit compliance, `as_of` cutoff & citation resolution, pending vs zero conventions, independent A/B test coverage, and test proposal presence.",
        "- **Trace checks**: Verified retrieval of campaign brief (`get_brief`), scopes (`list_eligible_scopes`), and creative/video/media inspection when requested.",
    ]
    if judge_results:
        j_pass = sum(1 for j in judge_results.values() if j.get("overall_pass"))
        eval_lines.append(
            f"- **LLM-as-Judge ({len(judge_results)}-case sample)**: {j_pass}/{len(judge_results)} ({round(100.0*j_pass/len(judge_results), 2)}%) overall pass."
        )

    eval_lines.extend(
        [
            "",
            "## Overall Pass Rate",
            "",
            f"- **Passed**: {passed} / {total} ({pass_rate}%)",
            "",
            "## Failure Taxonomy",
            "",
            "| Failure Category | Count | Example Case IDs |",
            "| --- | ---: | --- |",
        ]
    )
    if not failure_cats:
        eval_lines.append("| None | 0 | — |")
    else:
        for cat, cnt in failure_cats.most_common():
            exs = ", ".join(failure_examples.get(cat, []))
            eval_lines.append(f"| {cat} | {cnt} | {exs} |")

    eval_lines.extend(
        [
            "",
            "## Per-Case Verdicts",
            "",
            "| case_id | Verdict | Notes |",
            "| --- | --- | --- |",
        ]
    )
    for v in verdicts:
        status = "PASS" if v["pass"] else "FAIL"
        note = "All programmatic and trace checks passed." if v["pass"] else "; ".join(v["failures"][:3])
        note = note.replace("|", "/").replace("\n", " ")
        eval_lines.append(f"| {v['case_id']} | {status} | {note} |")

    eval_dir = CODE_DIR / "evaluation"
    eval_dir.mkdir(parents=True, exist_ok=True)
    (eval_dir / "evaluation.md").write_text("\n".join(eval_lines) + "\n", encoding="utf-8")
    write_usage_report(traces_list, total, eval_dir / "usage_report.md")
    print(f"Evaluation complete: {passed}/{total} ({pass_rate}%) passed. Reports written to code/evaluation/.")


if __name__ == "__main__":
    main()

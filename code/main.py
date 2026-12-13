"""CLI entrypoint for running the campaign budget allocation agent."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Dict, List

CODE_DIR = Path(__file__).resolve().parent
REPO_ROOT = CODE_DIR.parent
if str(CODE_DIR) not in sys.path:
    sys.path.insert(0, str(CODE_DIR))

from agent import run_case, run_case_single_pass
from llm_client import LLMClient
from tools import build_safe_fallback_plan, validate_plan
from tools.db import load_requests

OUTPUT_COLUMNS = [
    "case_id",
    "allocations_json",
    "unallocated_budget_usd",
    "decision_metrics_json",
    "creative_recommendations_json",
    "comparisons_json",
    "evidence_refs_json",
    "rationale",
]


def _compact_json(val: Any) -> str:
    return json.dumps(val, ensure_ascii=False, separators=(",", ":"))


def _plan_to_row(case_id: str, plan: Dict[str, Any]) -> Dict[str, Any]:
    unalloc = plan.get("unallocated_budget_usd", 0)
    if isinstance(unalloc, float) and unalloc.is_integer():
        unalloc = int(unalloc)
    return {
        "case_id": case_id,
        "allocations_json": _compact_json(plan.get("allocations_json", [])),
        "unallocated_budget_usd": unalloc,
        "decision_metrics_json": _compact_json(plan.get("decision_metrics_json", [])),
        "creative_recommendations_json": _compact_json(plan.get("creative_recommendations_json", [])),
        "comparisons_json": _compact_json(plan.get("comparisons_json", [])),
        "evidence_refs_json": _compact_json(plan.get("evidence_refs_json", [])),
        "rationale": (plan.get("rationale") or "").replace("\n", " ").strip(),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run campaign budget allocation agent.")
    parser.add_argument("--sample", action="store_true", help="Run on sample_marketing_requests.csv")
    parser.add_argument("--case-ids", type=str, default=None, help="Comma-separated case_ids to run")
    parser.add_argument("--limit", type=int, default=None, help="Max number of cases to run")
    parser.add_argument("--resume", action="store_true", help="Skip cases that already have a valid trace")
    parser.add_argument("--model", type=str, default=None, help="Override LLM model")
    parser.add_argument("--workers", type=int, default=16, help="Number of concurrent worker threads")
    parser.add_argument("--fast-local", action="store_true", help="Single-pass evidence-grounded LLM mode")
    parser.add_argument("--fallback-remaining", action="store_true", help="Fill remaining uncached cases with safe fallback plan")
    parser.add_argument("--output", type=str, default=str(REPO_ROOT / "output.csv"), help="Output CSV path")
    args = parser.parse_args()

    requests = load_requests(use_sample=args.sample)
    case_ids = list(requests.keys())
    if args.case_ids:
        wanted = {c.strip() for c in args.case_ids.split(",") if c.strip()}
        case_ids = [c for c in case_ids if c in wanted]
    if args.limit is not None:
        case_ids = case_ids[: args.limit]

    traces_dir = CODE_DIR / "traces"
    traces_dir.mkdir(parents=True, exist_ok=True)

    results_by_id: Dict[str, Dict[str, Any]] = {}
    to_run: List[str] = []

    for cid in case_ids:
        t_path = traces_dir / f"{cid}.json"
        if args.resume and t_path.exists():
            try:
                tr = json.loads(t_path.read_text(encoding="utf-8"))
                if tr.get("validation", {}).get("valid") and "plan" in tr:
                    results_by_id[cid] = tr["plan"]
                    continue
            except Exception:
                pass
        to_run.append(cid)

    print(f"Total cases: {len(case_ids)} | Resumed: {len(results_by_id)} | To run: {len(to_run)}")

    if to_run and args.fallback_remaining:
        from tools import compute_scope_metrics_summary, get_brief, get_request, list_eligible_scopes

        for cid in to_run:
            req = get_request(cid, use_sample=args.sample)
            as_of = req.get("as_of", "")
            brief = get_brief(req.get("campaign_id", ""))
            scopes = list_eligible_scopes(cid, as_of)
            summary = compute_scope_metrics_summary(cid, use_sample=args.sample)
            plan = build_safe_fallback_plan(cid, use_sample=args.sample)
            val_res = validate_plan(cid, plan, use_sample=args.sample)
            results_by_id[cid] = plan
            trace = {
                "case_id": cid,
                "model": "deterministic_fallback",
                "provider": "fallback",
                "fallback_used": True,
                "validation": val_res,
                "tool_calls": [
                    {"turn": 0, "tool": "get_request", "args": {"case_id": cid}, "result": req},
                    {"turn": 0, "tool": "get_brief", "args": {"campaign_id": req.get("campaign_id", "")}, "result": brief},
                    {"turn": 0, "tool": "list_eligible_scopes", "args": {"case_id": cid, "as_of": as_of}, "result": scopes},
                    {"turn": 0, "tool": "compute_scope_metrics_summary", "args": {"case_id": cid}, "result": summary},
                ],
                "usage_calls": [],
                "total_input_tokens": 0,
                "total_output_tokens": 0,
                "total_cost_usd": 0.0,
                "latency_ms": 0.0,
                "plan": plan,
            }
            (traces_dir / f"{cid}.json").write_text(
                json.dumps(trace, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        print(f"Filled {len(to_run)} remaining cases with validated safe fallback.")
    elif to_run:
        llm = LLMClient(model=args.model)
        runner = run_case_single_pass if args.fast_local else run_case
        with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
            futs = {
                pool.submit(runner, cid, llm, args.sample): cid
                for cid in to_run
            }
            done_cnt = 0
            for fut in as_completed(futs):
                cid = futs[fut]
                done_cnt += 1
                try:
                    res = fut.result()
                    results_by_id[cid] = res["plan"]
                    (traces_dir / f"{cid}.json").write_text(
                        json.dumps(res["trace"], ensure_ascii=False, indent=2),
                        encoding="utf-8",
                    )
                    status = "FALLBACK" if res["fallback_used"] else "OK"
                    if done_cnt % 10 == 0 or done_cnt == len(to_run) or res["fallback_used"]:
                        print(f"[{done_cnt}/{len(to_run)}] {cid}: {status} (cost=${res['trace']['total_cost_usd']:.4f})")
                except Exception as e:
                    print(f"[{done_cnt}/{len(to_run)}] {cid}: ERROR {e}", file=sys.stderr)

        print(f"Run stats: {json.dumps(llm.stats)}")

    # Write output.csv preserving request order
    out_path = Path(args.output)
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        writer = csv.DictWriter(f, fieldnames=OUTPUT_COLUMNS, lineterminator="\n")
        writer.writeheader()
        for cid in case_ids:
            if cid in results_by_id:
                writer.writerow(_plan_to_row(cid, results_by_id[cid]))
    print(f"Wrote {len(results_by_id)} rows to {out_path}")


if __name__ == "__main__":
    main()

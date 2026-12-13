"""Compare sample_run_output.csv against dataset/sample_output.csv as a sanity signal."""

import csv
import json
from pathlib import Path

def load_csv(path: str):
    with open(path, "r", encoding="utf-8") as f:
        return {r["case_id"]: r for r in csv.DictReader(f)}

def main():
    ref = load_csv("dataset/sample_output.csv")
    pred = load_csv("sample_run_output.csv")
    print(f"Ref rows: {len(ref)}, Pred rows: {len(pred)}")

    exact_alloc_match = 0
    pair_jaccards = []
    unalloc_diffs = []
    fallbacks = 0
    comp_type_issues = 0

    for cid, r in ref.items():
        p = pred.get(cid)
        if not p:
            print(f"MISSING: {cid}")
            continue
        t_path = Path("code/traces") / f"{cid}.json"
        if t_path.exists():
            tr = json.loads(t_path.read_text(encoding="utf-8"))
            if tr.get("fallback_used"):
                fallbacks += 1

        r_alloc = {(a["ad_variant_id"], a["scope"]["scope_id"]): float(a["allocation_usd"]) for a in json.loads(r["allocations_json"])}
        p_alloc = {(a["ad_variant_id"], a["scope"]["scope_id"]): float(a["allocation_usd"]) for a in json.loads(p["allocations_json"])}
        if r_alloc == p_alloc:
            exact_alloc_match += 1

        r_keys, p_keys = set(r_alloc.keys()), set(p_alloc.keys())
        jacc = 1.0 if (not r_keys and not p_keys) else len(r_keys & p_keys) / max(1, len(r_keys | p_keys))
        pair_jaccards.append(jacc)

        u_diff = abs(float(r["unallocated_budget_usd"]) - float(p["unallocated_budget_usd"]))
        unalloc_diffs.append(u_diff)

        for c in json.loads(p["comparisons_json"]):
            for k in ("arms", "varied", "held_fixed"):
                if k in c and not (isinstance(c[k], list) and all(isinstance(x, str) for x in c[k])):
                    comp_type_issues += 1
                    break

        if jacc < 1.0 or u_diff > 1.0:
            print(f"DIFF {cid}: jacc={jacc:.2f}, ref_alloc={r_alloc}, pred_alloc={p_alloc}, ref_unalloc={r['unallocated_budget_usd']}, pred_unalloc={p['unallocated_budget_usd']}")

    print(f"\nExact alloc match: {exact_alloc_match}/{len(ref)}")
    print(f"Mean pair Jaccard: {sum(pair_jaccards)/max(1, len(pair_jaccards)):.3f}")
    print(f"Mean abs unallocated diff: ${sum(unalloc_diffs)/max(1, len(unalloc_diffs)):.2f}")
    print(f"Fallbacks used: {fallbacks}/{len(ref)}")
    print(f"Comparisons list-of-str issues: {comp_type_issues}")

if __name__ == "__main__":
    main()

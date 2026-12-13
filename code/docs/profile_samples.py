import csv
import glob
import json
import re

brief_map = {}
for p in sorted(glob.glob("dataset/campaign_briefs/*.md")):
    txt = open(p, encoding="utf-8").read()
    m = re.search(r"campaign_\d+", txt)
    if m:
        brief_map[m.group(0)] = p
print("Briefs mapped:", len(brief_map), "sample:", list(brief_map.items())[:3])

with open("dataset/sample_output.csv", encoding="utf-8") as f:
    rows = list(csv.DictReader(f))
print("Sample output rows:", len(rows))
for cid in ["case_12", "case_27", "case_32", "case_33", "case_34", "case_636", "case_637"]:
    r = next(x for x in rows if x["case_id"] == cid)
    print(f"\n--- {cid} ---")
    print("allocations:", r["allocations_json"])
    print("unallocated:", r["unallocated_budget_usd"])
    print("decision_metrics[0]:", json.loads(r["decision_metrics_json"])[:1])
    print("creative_recs:", r["creative_recommendations_json"])
    print("comparisons:", r["comparisons_json"])
    print("rationale:", r["rationale"])

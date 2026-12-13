import csv
import sqlite3

def main():
    print("=== MARKETING REQUESTS DISTRIBUTIONS ===")
    with open("dataset/marketing_requests.csv", "r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for col in ["objective", "secondary_operator", "outcome_value_usd", "incentive_cost_usd"]:
        vals = {}
        for r in rows:
            v = r[col]
            vals[v] = vals.get(v, 0) + 1
        print(f"  {col}: {dict(sorted(vals.items(), key=lambda x: -x[1])[:15])}")
    budgets = [float(r["budget_usd"]) for r in rows]
    print(f"  budget_usd: min={min(budgets)}, max={max(budgets)}, zero_count={sum(b==0 for b in budgets)}")

    print("\n=== ADS.SQLITE ===")
    conn = sqlite3.connect("dataset/ads.sqlite")
    print("  ad_source:", conn.execute("SELECT ad_source, COUNT(*) FROM ads GROUP BY ad_source").fetchall())
    conn.close()

    print("\n=== CASE_SCOPES.SQLITE ===")
    conn = sqlite3.connect("dataset/case_scopes.sqlite")
    print("  eligible:", conn.execute("SELECT eligible, COUNT(*) FROM case_scopes GROUP BY eligible").fetchall())
    print("  eligible=1 & max_spend_usd IS NULL:", conn.execute("SELECT COUNT(*) FROM case_scopes WHERE eligible=1 AND max_spend_usd IS NULL").fetchone()[0])
    print("  eligible=1 & max_spend_usd=0:", conn.execute("SELECT COUNT(*) FROM case_scopes WHERE eligible=1 AND max_spend_usd=0").fetchone()[0])
    conn.close()

    print("\n=== AD_LIMITS.SQLITE ===")
    conn = sqlite3.connect("dataset/ad_limits.sqlite")
    print("  null reported_on:", conn.execute("SELECT COUNT(*) FROM ad_limits WHERE reported_on IS NULL").fetchone()[0])
    print("  null effective_on:", conn.execute("SELECT COUNT(*) FROM ad_limits WHERE effective_on IS NULL").fetchone()[0])
    print("  remaining_capacity not null:", conn.execute("SELECT COUNT(*) FROM ad_limits WHERE remaining_capacity IS NOT NULL").fetchone()[0])
    conn.close()

    print("\n=== DELIVERY_REPORT.SQLITE ===")
    conn = sqlite3.connect("dataset/delivery_report.sqlite")
    print("  multi-delivery per (scope_id, ad_id):", conn.execute("SELECT COUNT(*) FROM (SELECT scope_id, ad_id, COUNT(*) c FROM delivery_report GROUP BY scope_id, ad_id HAVING c > 1)").fetchone()[0])
    print("  null delivery_date:", conn.execute("SELECT COUNT(*) FROM delivery_report WHERE delivery_date IS NULL").fetchone()[0])
    conn.close()

    print("\n=== OUTCOME_REPORTS.SQLITE ===")
    conn = sqlite3.connect("dataset/outcome_reports.sqlite")
    print("  stages:", conn.execute("SELECT stage, COUNT(*) FROM outcome_reports GROUP BY stage").fetchall())
    print("  null count:", conn.execute("SELECT COUNT(*) FROM outcome_reports WHERE count IS NULL").fetchone()[0])
    print("  null reported_on:", conn.execute("SELECT COUNT(*) FROM outcome_reports WHERE reported_on IS NULL").fetchone()[0])
    print("  not null settles_on:", conn.execute("SELECT COUNT(*) FROM outcome_reports WHERE settles_on IS NOT NULL").fetchone()[0])
    print("  measurement_definition not null:", conn.execute("SELECT COUNT(*) FROM outcome_reports WHERE measurement_definition IS NOT NULL").fetchone()[0])
    print("  sample pending/settles_on:", conn.execute("SELECT * FROM outcome_reports WHERE count IS NULL OR settles_on IS NOT NULL LIMIT 3").fetchall())
    conn.close()

    print("\n=== SECONDARY_REPORTS.SQLITE ===")
    conn = sqlite3.connect("dataset/secondary_reports.sqlite")
    print("  null numerator:", conn.execute("SELECT COUNT(*) FROM secondary_reports WHERE numerator IS NULL").fetchone()[0])
    print("  null denominator:", conn.execute("SELECT COUNT(*) FROM secondary_reports WHERE denominator IS NULL").fetchone()[0])
    print("  denominator=0:", conn.execute("SELECT COUNT(*) FROM secondary_reports WHERE denominator = 0").fetchone()[0])
    print("  null reported_on:", conn.execute("SELECT COUNT(*) FROM secondary_reports WHERE reported_on IS NULL").fetchone()[0])
    print("  not null settles_on:", conn.execute("SELECT COUNT(*) FROM secondary_reports WHERE settles_on IS NOT NULL").fetchone()[0])
    print("  sample pending:", conn.execute("SELECT * FROM secondary_reports WHERE numerator IS NULL OR settles_on IS NOT NULL LIMIT 3").fetchall())
    conn.close()

    print("\n=== AB_TESTS.SQLITE ===")
    conn = sqlite3.connect("dataset/ab_tests.sqlite")
    print("  distinct comparison_id:", conn.execute("SELECT COUNT(DISTINCT comparison_id) FROM ab_tests").fetchone()[0])
    print("  null reported_on:", conn.execute("SELECT COUNT(*) FROM ab_tests WHERE reported_on IS NULL").fetchone()[0])
    print("  multi-delivery arms:", conn.execute("SELECT COUNT(*) FROM (SELECT comparison_id, arm_id, COUNT(*) c FROM ab_tests GROUP BY comparison_id, arm_id HAVING c > 1)").fetchone()[0])
    conn.close()

if __name__ == "__main__":
    main()

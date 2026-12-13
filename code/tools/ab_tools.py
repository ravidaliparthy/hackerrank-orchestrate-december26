"""A/B test retrieval and statistical analysis tools (z-test, Fisher exact, lift, 95% CI)."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

from scipy import stats

from .db import get_connection, is_on_or_before, is_settled_by
from .retrieval_tools import _resolve_as_of, query_delivery


def get_ab_tests(
    case_id: str,
    as_of: Optional[str] = None,
    success_event: Optional[str] = None,
    secondary_metric: Optional[str] = None,
) -> Dict[str, Any]:
    """Retrieve completed A/B comparisons linked to case_id deliveries with reported_on <= as_of."""
    as_of = _resolve_as_of(case_id, as_of)
    deliv_res = query_delivery(case_id=case_id, as_of=as_of)
    deliv_map = {d["delivery_id"]: d for d in deliv_res["deliveries"]}
    if not deliv_map:
        return {"case_id": case_id, "as_of": as_of, "ab_tests": []}

    conn = get_connection("ab_tests.sqlite")
    placeholders = ",".join("?" for _ in deliv_map)
    rows = conn.execute(
        f"SELECT DISTINCT comparison_id FROM ab_tests WHERE delivery_id IN ({placeholders})",
        list(deliv_map.keys()),
    ).fetchall()
    comp_ids = [r["comparison_id"] for r in rows]
    if not comp_ids:
        conn.close()
        return {"case_id": case_id, "as_of": as_of, "ab_tests": []}

    c_ph = ",".join("?" for _ in comp_ids)
    all_rows = conn.execute(
        f"SELECT * FROM ab_tests WHERE comparison_id IN ({c_ph}) ORDER BY comparison_id, arm_id, delivery_id",
        comp_ids,
    ).fetchall()
    conn.close()

    # Load delivery, outcome, and secondary data for all referenced deliveries
    all_deliv_ids = sorted({r["delivery_id"] for r in all_rows})
    d_ph = ",".join("?" for _ in all_deliv_ids)

    conn_d = get_connection("delivery_report.sqlite")
    d_rows = {
        r["delivery_id"]: dict(r)
        for r in conn_d.execute(
            f"SELECT * FROM delivery_report WHERE delivery_id IN ({d_ph})", all_deliv_ids
        ).fetchall()
    }
    conn_d.close()

    conn_o = get_connection("outcome_reports.sqlite")
    o_rows = [
        dict(r)
        for r in conn_o.execute(
            f"SELECT * FROM outcome_reports WHERE delivery_id IN ({d_ph})", all_deliv_ids
        ).fetchall()
    ]
    conn_o.close()

    conn_s = get_connection("secondary_reports.sqlite")
    s_rows = [
        dict(r)
        for r in conn_s.execute(
            f"SELECT * FROM secondary_reports WHERE delivery_id IN ({d_ph})", all_deliv_ids
        ).fetchall()
    ]
    conn_s.close()

    grouped: Dict[str, Dict[str, Any]] = {}
    for r in all_rows:
        d_row = dict(r)
        if not is_on_or_before(d_row.get("reported_on"), as_of):
            continue
        cid = d_row["comparison_id"]
        comp = grouped.setdefault(
            cid,
            {
                "comparison_id": cid,
                "source_id": cid,
                "reported_on": d_row.get("reported_on"),
                "arms": {},
            },
        )
        arm = comp["arms"].setdefault(
            d_row["arm_id"],
            {
                "arm_id": d_row["arm_id"],
                "assignment_method": d_row.get("assignment_method"),
                "changed_element": d_row.get("changed_element"),
                "held_fixed": d_row.get("held_fixed"),
                "delivery_ids": [],
                "ad_ids": set(),
                "spend_usd": 0.0,
                "impressions": 0,
                "clicks": 0,
                "qualifying_outcomes": 0,
                "outcome_pending": False,
                "outcome_report_ids": [],
                "sec_numerator": 0,
                "sec_denominator": 0,
                "sec_pending": False,
                "secondary_report_ids": [],
            },
        )
        did = d_row["delivery_id"]
        arm["delivery_ids"].append(did)
        deliv = d_rows.get(did, {})
        if deliv and is_on_or_before(deliv.get("delivery_date"), as_of):
            arm["ad_ids"].add(deliv.get("ad_id"))
            arm["spend_usd"] += float(deliv.get("spend_usd") or 0.0)
            arm["impressions"] += int(deliv.get("impressions") or 0)
            arm["clicks"] += int(deliv.get("clicks") or 0)

        for o in o_rows:
            if o["delivery_id"] != did or not is_on_or_before(o.get("reported_on"), as_of):
                continue
            if success_event and o["event"] != success_event:
                continue
            if not success_event and o["stage"] != "outcome":
                continue
            arm["outcome_report_ids"].append(o["report_id"])
            if is_settled_by(o.get("reported_on"), o.get("settles_on"), as_of) and o["count"] is not None:
                arm["qualifying_outcomes"] += int(o["count"])
            else:
                arm["outcome_pending"] = True

        for s in s_rows:
            if s["delivery_id"] != did or not is_on_or_before(s.get("reported_on"), as_of):
                continue
            if secondary_metric and s["metric"] != secondary_metric:
                continue
            arm["secondary_report_ids"].append(s["report_id"])
            if (
                is_settled_by(s.get("reported_on"), s.get("settles_on"), as_of)
                and s["numerator"] is not None
                and s["denominator"]
            ):
                arm["sec_numerator"] += int(s["numerator"])
                arm["sec_denominator"] += int(s["denominator"])
            else:
                arm["sec_pending"] = True

    results = []
    for cid, comp in sorted(grouped.items()):
        arms_list = []
        for aid, arm in sorted(comp["arms"].items()):
            arm["ad_ids"] = sorted(x for x in arm["ad_ids"] if x)
            arm["spend_usd"] = round(arm["spend_usd"], 2)
            qo = arm["qualifying_outcomes"]
            arm["cost_per_outcome"] = (
                round(arm["spend_usd"] / qo, 2)
                if not arm["outcome_pending"] and qo > 0
                else None
            )
            arm["secondary_rate_pct"] = (
                round(100.0 * arm["sec_numerator"] / arm["sec_denominator"], 2)
                if not arm["sec_pending"] and arm["sec_denominator"] > 0
                else None
            )
            arms_list.append(arm)
        comp["arms"] = arms_list
        results.append(comp)

    return {"case_id": case_id, "as_of": as_of, "ab_tests": results}


def run_ab_analysis(
    arm_a_successes: int,
    arm_a_total: int,
    arm_b_successes: int,
    arm_b_total: int,
    arm_a_spend_usd: Optional[float] = None,
    arm_b_spend_usd: Optional[float] = None,
    alpha: float = 0.05,
) -> Dict[str, Any]:
    """Run two-proportion z-test and Fisher's exact test with lift, 95% CI, and sample-size check."""
    if arm_a_total <= 0 or arm_b_total <= 0:
        return {"error": "Both arms must have positive denominators."}

    p_a = arm_a_successes / arm_a_total
    p_b = arm_b_successes / arm_b_total
    diff = p_b - p_a
    rel_lift = (diff / p_a) if p_a > 0 else None

    # Pooled two-proportion z-test
    p_pool = (arm_a_successes + arm_b_successes) / (arm_a_total + arm_b_total)
    se_pool = math.sqrt(max(1e-12, p_pool * (1 - p_pool) * (1 / arm_a_total + 1 / arm_b_total)))
    z_stat = diff / se_pool
    z_pval = float(2 * (1 - stats.norm.cdf(abs(z_stat))))

    # Fisher's exact test
    table = [
        [arm_a_successes, max(0, arm_a_total - arm_a_successes)],
        [arm_b_successes, max(0, arm_b_total - arm_b_successes)],
    ]
    _, fisher_pval = stats.fisher_exact(table)

    # Unpooled 95% CI for difference (p_b - p_a)
    se_unpooled = math.sqrt(
        max(1e-12, p_a * (1 - p_a) / arm_a_total + p_b * (1 - p_b) / arm_b_total)
    )
    z_crit = stats.norm.ppf(1 - alpha / 2)
    ci_low = diff - z_crit * se_unpooled
    ci_high = diff + z_crit * se_unpooled

    equal_exposure = None
    if arm_a_spend_usd is not None and arm_b_spend_usd is not None and max(arm_a_spend_usd, arm_b_spend_usd) > 0:
        ratio = min(arm_a_spend_usd, arm_b_spend_usd) / max(arm_a_spend_usd, arm_b_spend_usd)
        equal_exposure = ratio >= 0.90

    significant = bool(fisher_pval < alpha)
    underpowered = bool(min(arm_a_total, arm_b_total) < 30 or (not significant and abs(diff) < 0.05))
    if significant:
        verdict = "significant_difference"
    elif underpowered:
        verdict = "underpowered_or_inconclusive"
    else:
        verdict = "no_significant_difference"

    return {
        "arm_a_rate_pct": round(p_a * 100, 2),
        "arm_b_rate_pct": round(p_b * 100, 2),
        "absolute_diff_pct_pts": round(diff * 100, 2),
        "relative_lift_pct": round(rel_lift * 100, 2) if rel_lift is not None else None,
        "ci_95_diff_pct_pts": [round(ci_low * 100, 2), round(ci_high * 100, 2)],
        "z_stat": round(z_stat, 4),
        "z_p_value": round(z_pval, 4),
        "fisher_p_value": round(float(fisher_pval), 4),
        "equal_spend_exposure": equal_exposure,
        "verdict": verdict,
    }

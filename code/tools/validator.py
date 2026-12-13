"""Deterministic plan validator and safe fallback builder."""

from __future__ import annotations

from functools import lru_cache
from typing import Any, Dict, List, Set, Tuple

from .db import get_connection, is_on_or_before
from .retrieval_tools import (
    compute_scope_metrics_summary,
    get_request,
    list_eligible_scopes,
)


@lru_cache(maxsize=1)
def _load_valid_source_dates() -> Dict[str, str]:
    """Map every source_id in the SQLite tables to its earliest/relevant date ('' if timeless)."""
    dates: Dict[str, str] = {}

    conn = get_connection("case_scopes.sqlite")
    for r in conn.execute("SELECT scope_id FROM case_scopes"):
        dates[r["scope_id"]] = ""
    conn.close()

    conn = get_connection("ads.sqlite")
    for r in conn.execute("SELECT ad_id FROM ads"):
        dates[r["ad_id"]] = ""
    conn.close()

    conn = get_connection("ad_limits.sqlite")
    for r in conn.execute("SELECT limit_id, reported_on FROM ad_limits"):
        dates[r["limit_id"]] = r["reported_on"] or ""
    conn.close()

    conn = get_connection("delivery_report.sqlite")
    for r in conn.execute("SELECT delivery_id, delivery_date FROM delivery_report"):
        dates[r["delivery_id"]] = r["delivery_date"] or ""
    conn.close()

    conn = get_connection("outcome_reports.sqlite")
    for r in conn.execute("SELECT report_id, reported_on FROM outcome_reports"):
        dates[r["report_id"]] = r["reported_on"] or ""
    conn.close()

    conn = get_connection("secondary_reports.sqlite")
    for r in conn.execute("SELECT report_id, reported_on FROM secondary_reports"):
        dates[r["report_id"]] = r["reported_on"] or ""
    conn.close()

    conn = get_connection("ab_tests.sqlite")
    for r in conn.execute("SELECT DISTINCT comparison_id, reported_on FROM ab_tests"):
        dates[r["comparison_id"]] = r["reported_on"] or ""
    conn.close()

    conn = get_connection("video_segment_metrics.sqlite")
    for r in conn.execute("SELECT segment_report_id, reported_on FROM video_segment_metrics"):
        dates[r["segment_report_id"]] = r["reported_on"] or ""
    conn.close()

    return dates


def validate_plan(
    case_id: str,
    plan: Dict[str, Any],
    use_sample: bool = False,
) -> Dict[str, Any]:
    """Deterministically validate a candidate plan against schema, budget, eligibility, caps, secondary limit, and citations."""
    errors: List[str] = []
    req = get_request(case_id, use_sample=use_sample)
    if "error" in req:
        return {"valid": False, "errors": [req["error"]]}

    as_of = req["as_of"]
    budget = float(req["budget_usd"])

    required_keys = [
        "allocations_json",
        "unallocated_budget_usd",
        "decision_metrics_json",
        "creative_recommendations_json",
        "comparisons_json",
        "evidence_refs_json",
        "rationale",
    ]
    for k in required_keys:
        if k not in plan:
            errors.append(f"Missing required key: {k}")

    for list_k in (
        "allocations_json",
        "decision_metrics_json",
        "creative_recommendations_json",
        "comparisons_json",
        "evidence_refs_json",
    ):
        if list_k in plan and not isinstance(plan[list_k], list):
            errors.append(f"{list_k} must be a list of objects.")

    if not isinstance(plan.get("rationale"), str) or not plan["rationale"].strip():
        errors.append("rationale must be a non-empty string.")

    unalloc = plan.get("unallocated_budget_usd")
    if not isinstance(unalloc, (int, float)) or unalloc < -1e-6:
        errors.append(f"unallocated_budget_usd must be a non-negative number, got {unalloc}.")
        unalloc = 0.0

    allocs = plan.get("allocations_json") or []
    if not isinstance(allocs, list):
        allocs = []

    scopes_info = list_eligible_scopes(case_id, as_of)
    scopes_map = {s["scope_id"]: s for s in scopes_info["scopes"]}
    summary_data = compute_scope_metrics_summary(case_id, use_sample=use_sample)
    summary_map = {
        (s["ad_variant_id"], s["scope_id"]): s for s in summary_data.get("summaries", [])
    }

    conn_ads = get_connection("ads.sqlite")
    ads_map = {r["ad_id"]: dict(r) for r in conn_ads.execute("SELECT * FROM ads").fetchall()}
    conn_ads.close()

    total_alloc = 0.0
    scope_totals: Dict[str, float] = {}
    pair_totals: Dict[Tuple[str, str], float] = {}

    for idx, a in enumerate(allocs):
        if not isinstance(a, dict):
            errors.append(f"allocations_json[{idx}] must be an object.")
            continue
        ad_id = a.get("ad_variant_id")
        sc_obj = a.get("scope") or {}
        scope_id = sc_obj.get("scope_id") if isinstance(sc_obj, dict) else None
        amt = a.get("allocation_usd")

        if not ad_id or not scope_id or not isinstance(amt, (int, float)):
            errors.append(f"allocations_json[{idx}] missing ad_variant_id, scope.scope_id, or numeric allocation_usd.")
            continue
        if amt <= 0:
            errors.append(f"allocations_json[{idx}] allocation_usd must be > 0 (got {amt}).")
            continue

        total_alloc += float(amt)
        scope_totals[scope_id] = scope_totals.get(scope_id, 0.0) + float(amt)
        pair_totals[(ad_id, scope_id)] = pair_totals.get((ad_id, scope_id), 0.0) + float(amt)

        sc = scopes_map.get(scope_id)
        if not sc:
            errors.append(f"Scope {scope_id} does not belong to {case_id}.")
            continue
        if not sc["is_eligible"]:
            errors.append(f"Scope {scope_id} is ineligible (eligible={sc.get('eligible')}).")
        if sc["is_closed"]:
            errors.append(f"Scope {scope_id} is closed (max_spend_usd={sc.get('max_spend_usd')}).")

        ad = ads_map.get(ad_id)
        if not ad:
            errors.append(f"Unknown ad_variant_id {ad_id}.")
        elif ad.get("ad_source") != "campaign":
            errors.append(f"Ad {ad_id} has ad_source={ad.get('ad_source')}; peer/competitor ads cannot be funded.")

        sm = summary_map.get((ad_id, scope_id))
        if not sm:
            errors.append(f"No delivery/metrics evidence found for ({ad_id}, {scope_id}) by {as_of}.")
        else:
            sec = sm["secondary"]
            if sec["status"] != "confirmed" or sec["meets_limit"] is not True:
                errors.append(
                    f"({ad_id}, {scope_id}) fails or has unconfirmed secondary limit: status={sec['status']}, value={sec['value']}, meets_limit={sec['meets_limit']}."
                )

    for scope_id, s_amt in scope_totals.items():
        sc = scopes_map.get(scope_id)
        if sc and sc.get("max_spend_usd") is not None:
            cap = float(sc["max_spend_usd"])
            if s_amt > cap + 1e-6:
                errors.append(f"Scope {scope_id} total allocation {s_amt} exceeds scope cap {cap}.")

    for (ad_id, scope_id), p_amt in pair_totals.items():
        sm = summary_map.get((ad_id, scope_id))
        if sm and p_amt > sm["effective_cap_usd"] + 1e-6:
            errors.append(
                f"({ad_id}, {scope_id}) allocation {p_amt} exceeds effective cap {sm['effective_cap_usd']}."
            )

    if abs((total_alloc + float(unalloc)) - budget) > 0.011:
        errors.append(
            f"Budget mismatch: allocated ({total_alloc}) + unallocated ({unalloc}) = {total_alloc + float(unalloc)} != budget ({budget})."
        )

    # Validate citations
    valid_dates = _load_valid_source_dates()
    valid_static: Set[str] = {case_id, req["campaign_id"]}
    for idx, ref in enumerate(plan.get("evidence_refs_json") or []):
        if not isinstance(ref, dict) or not ref.get("source_id"):
            errors.append(f"evidence_refs_json[{idx}] missing source_id.")
            continue
        sid = ref["source_id"]
        if sid in valid_static:
            continue
        if sid not in valid_dates:
            errors.append(f"evidence_refs_json[{idx}] unknown source_id: {sid}")
        elif valid_dates[sid] and not is_on_or_before(valid_dates[sid], as_of):
            errors.append(f"evidence_refs_json[{idx}] temporal leakage: {sid} dated {valid_dates[sid]} > as_of {as_of}.")

    for idx, comp in enumerate(plan.get("comparisons_json") or []):
        if not isinstance(comp, dict):
            errors.append(f"comparisons_json[{idx}] must be an object.")
            continue
        for list_str_k in ("arms", "varied", "held_fixed"):
            val_k = comp.get(list_str_k)
            if not isinstance(val_k, list) or not all(isinstance(x, str) for x in val_k):
                errors.append(f"comparisons_json[{idx}].{list_str_k} must be a list of strings.")
        if comp.get("status") == "analyzed":
            cid = comp.get("comparison_id")
            if not cid or cid not in valid_dates:
                errors.append(f"comparisons_json[{idx}] invalid analyzed comparison_id: {cid}")
            elif valid_dates[cid] and not is_on_or_before(valid_dates[cid], as_of):
                errors.append(f"comparisons_json[{idx}] temporal leakage: {cid} dated {valid_dates[cid]} > {as_of}.")

    return {"valid": len(errors) == 0, "errors": errors}


def build_safe_fallback_plan(case_id: str, use_sample: bool = False) -> Dict[str, Any]:
    """Construct a conservative, 100% rule-compliant fallback plan when LLM repair fails."""
    req = get_request(case_id, use_sample=use_sample)
    budget = float(req["budget_usd"])
    summary = compute_scope_metrics_summary(case_id, use_sample=use_sample)

    eligible_passing = [
        s
        for s in summary.get("summaries", [])
        if s["fundable"]
        and s["effective_cap_usd"] > 0
        and s["secondary"]["status"] == "confirmed"
        and s["secondary"]["meets_limit"] is True
        and s["primary"]["status"] == "confirmed"
        and s["primary"]["value"] is not None
    ]

    obj = req["objective"]
    if obj == "cost_per_outcome":
        eligible_passing.sort(key=lambda s: s["primary"]["value"])
    else:
        eligible_passing.sort(key=lambda s: -s["primary"]["value"])

    allocs = []
    remaining = budget
    used_scopes: Set[str] = set()
    refs = [{"source_id": case_id, "detail": f"Budget ${budget}, cutoff {req['as_of']}."}]

    for s in eligible_passing:
        if s["scope_id"] in used_scopes or remaining <= 0:
            continue
        if obj == "net_value" and s["primary"]["value"] <= 0:
            continue
        amt = round(min(remaining, s["effective_cap_usd"]), 2)
        if amt <= 0:
            continue
        allocs.append(
            {
                "ad_variant_id": s["ad_variant_id"],
                "scope": {"scope_id": s["scope_id"]},
                "allocation_usd": int(amt) if amt == int(amt) else amt,
            }
        )
        used_scopes.add(s["scope_id"])
        remaining = round(remaining - amt, 2)
        refs.append({"source_id": s["scope_id"], "detail": f"Eligible scope cap ${s['effective_cap_usd']}."})
        for rid in s["secondary_report_ids"][:1]:
            refs.append({"source_id": rid, "detail": f"Confirmed secondary {s['secondary']['value']}%."})

    decision_metrics = [
        {
            "ad_variant_id": s["ad_variant_id"],
            "scope": {"scope_id": s["scope_id"]},
            "spend_usd": s["spend_usd"],
            "qualifying_outcomes": s["qualifying_outcomes"],
            "primary": s["primary"],
            "secondary": {
                k: s["secondary"][k]
                for k in ("name", "value", "unit", "status", "operator", "limit", "meets_limit")
            },
        }
        for s in summary.get("summaries", [])
    ]

    unalloc = int(remaining) if remaining == int(remaining) else round(remaining, 2)
    return {
        "allocations_json": allocs,
        "unallocated_budget_usd": unalloc,
        "decision_metrics_json": decision_metrics,
        "creative_recommendations_json": [],
        "comparisons_json": [],
        "evidence_refs_json": refs,
        "rationale": "Conservative fallback allocation using only confirmed, eligible, within-cap variants passing the secondary metric limit.",
    }

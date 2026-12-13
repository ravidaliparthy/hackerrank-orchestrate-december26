"""Typed retrieval tools with strict as_of cutoff enforcement and row IDs for citation."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

from .db import (
    get_connection,
    is_on_or_before,
    is_settled_by,
    load_requests,
    read_brief,
)


def get_request(case_id: str, use_sample: bool = False) -> Dict[str, Any]:
    """Retrieve the marketing request row for a given case_id."""
    reqs = load_requests(use_sample=use_sample)
    if case_id not in reqs:
        other = load_requests(use_sample=not use_sample)
        if case_id in other:
            row = dict(other[case_id])
        else:
            return {"error": f"Unknown case_id: {case_id}"}
    else:
        row = dict(reqs[case_id])

    for num_col in ("budget_usd", "outcome_value_usd", "incentive_cost_usd", "secondary_limit_pct"):
        val = row.get(num_col)
        row[num_col] = float(val) if val not in (None, "") else None
    row["source_id"] = case_id
    return row


def get_brief(campaign_id: str) -> Dict[str, Any]:
    """Retrieve the campaign brief markdown for a campaign_id."""
    return read_brief(campaign_id)


def _resolve_as_of(case_id: str, as_of: Optional[str]) -> str:
    if as_of:
        return as_of
    req = get_request(case_id, use_sample=False)
    if "error" in req:
        req = get_request(case_id, use_sample=True)
    return req.get("as_of", "")


def list_eligible_scopes(case_id: str, as_of: Optional[str] = None) -> Dict[str, Any]:
    """Return all scopes for case_id (marking eligible vs ineligible/closed) and active ad_limits <= as_of."""
    as_of = _resolve_as_of(case_id, as_of)
    conn_s = get_connection("case_scopes.sqlite")
    scopes = [
        dict(r)
        for r in conn_s.execute(
            "SELECT * FROM case_scopes WHERE case_id = ? ORDER BY scope_id", (case_id,)
        ).fetchall()
    ]
    conn_s.close()

    scope_ids = [s["scope_id"] for s in scopes]
    ad_limits: List[Dict[str, Any]] = []
    if scope_ids:
        conn_l = get_connection("ad_limits.sqlite")
        placeholders = ",".join("?" for _ in scope_ids)
        rows = conn_l.execute(
            f"SELECT * FROM ad_limits WHERE scope_id IN ({placeholders}) ORDER BY limit_id",
            scope_ids,
        ).fetchall()
        conn_l.close()
        for r in rows:
            d = dict(r)
            if is_on_or_before(d.get("reported_on"), as_of) and is_on_or_before(
                d.get("effective_on"), as_of
            ):
                d["source_id"] = d["limit_id"]
                ad_limits.append(d)

    for s in scopes:
        s["source_id"] = s["scope_id"]
        s["is_eligible"] = bool(s.get("eligible") == 1)
        s["is_closed"] = s.get("max_spend_usd") is not None and float(s["max_spend_usd"]) <= 0.0

    return {
        "case_id": case_id,
        "as_of": as_of,
        "scopes": scopes,
        "ad_limits": ad_limits,
    }


def _get_case_scope_ids(case_id: str) -> Dict[str, Dict[str, Any]]:
    conn = get_connection("case_scopes.sqlite")
    rows = conn.execute("SELECT * FROM case_scopes WHERE case_id = ?", (case_id,)).fetchall()
    conn.close()
    return {r["scope_id"]: dict(r) for r in rows}


def _get_ads_map() -> Dict[str, Dict[str, Any]]:
    conn = get_connection("ads.sqlite")
    rows = conn.execute("SELECT * FROM ads").fetchall()
    conn.close()
    return {r["ad_id"]: dict(r) for r in rows}


def query_delivery(
    case_id: str,
    as_of: str,
    scope_id: Optional[str] = None,
    ad_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Query delivery_report rows for case_id with delivery_date <= as_of."""
    scopes_map = _get_case_scope_ids(case_id)
    ads_map = _get_ads_map()
    target_scopes = [scope_id] if scope_id and scope_id in scopes_map else list(scopes_map.keys())
    if not target_scopes:
        return {"case_id": case_id, "as_of": as_of, "deliveries": []}

    conn = get_connection("delivery_report.sqlite")
    placeholders = ",".join("?" for _ in target_scopes)
    sql = f"SELECT * FROM delivery_report WHERE scope_id IN ({placeholders})"
    params: List[Any] = list(target_scopes)
    if ad_id:
        sql += " AND ad_id = ?"
        params.append(ad_id)
    sql += " ORDER BY delivery_id"
    rows = conn.execute(sql, params).fetchall()
    conn.close()

    deliveries = []
    for r in rows:
        d = dict(r)
        if not is_on_or_before(d.get("delivery_date"), as_of):
            continue
        sc = scopes_map.get(d["scope_id"], {})
        ad = ads_map.get(d["ad_id"], {})
        d["source_id"] = d["delivery_id"]
        d["scope_eligible"] = bool(sc.get("eligible") == 1)
        d["ad_source"] = ad.get("ad_source")
        d["brand"] = ad.get("brand")
        d["fundable"] = bool(sc.get("eligible") == 1 and ad.get("ad_source") == "campaign")
        deliveries.append(d)

    return {"case_id": case_id, "as_of": as_of, "deliveries": deliveries}


def query_outcomes(
    case_id: str,
    as_of: str,
    scope_id: Optional[str] = None,
    ad_id: Optional[str] = None,
    success_event: Optional[str] = None,
) -> Dict[str, Any]:
    """Query outcome_reports for deliveries of case_id with reported_on <= as_of.

    Enforces pending status if count is None or settles_on > as_of.
    """
    deliv_res = query_delivery(case_id=case_id, as_of=as_of, scope_id=scope_id, ad_id=ad_id)
    deliveries = {d["delivery_id"]: d for d in deliv_res["deliveries"]}
    if not deliveries:
        return {"case_id": case_id, "as_of": as_of, "outcome_reports": []}

    conn = get_connection("outcome_reports.sqlite")
    placeholders = ",".join("?" for _ in deliveries)
    rows = conn.execute(
        f"SELECT * FROM outcome_reports WHERE delivery_id IN ({placeholders}) ORDER BY report_id",
        list(deliveries.keys()),
    ).fetchall()
    conn.close()

    reports = []
    for r in rows:
        o = dict(r)
        if not is_on_or_before(o.get("reported_on"), as_of):
            continue
        d = deliveries[o["delivery_id"]]
        settled = is_settled_by(o.get("reported_on"), o.get("settles_on"), as_of)
        o["source_id"] = o["report_id"]
        o["scope_id"] = d["scope_id"]
        o["ad_id"] = d["ad_id"]
        o["matches_success_event"] = (
            bool(success_event and o.get("event") == success_event)
            if success_event
            else None
        )
        if not settled or o.get("count") is None:
            o["status"] = "pending"
            o["count"] = None
        else:
            o["status"] = "confirmed"
        reports.append(o)

    return {"case_id": case_id, "as_of": as_of, "outcome_reports": reports}


def _eval_secondary(value: float, operator: str, limit_pct: float) -> bool:
    if operator == "<=":
        return value <= limit_pct + 1e-9
    if operator == ">=":
        return value >= limit_pct - 1e-9
    if operator == "<":
        return value < limit_pct
    if operator == ">":
        return value > limit_pct
    raise ValueError(f"Unsupported secondary_operator: {operator}")


def query_secondary(
    case_id: str,
    as_of: str,
    scope_id: Optional[str] = None,
    ad_id: Optional[str] = None,
    secondary_operator: Optional[str] = None,
    secondary_limit_pct: Optional[float] = None,
) -> Dict[str, Any]:
    """Query secondary_reports for deliveries of case_id with reported_on <= as_of."""
    deliv_res = query_delivery(case_id=case_id, as_of=as_of, scope_id=scope_id, ad_id=ad_id)
    deliveries = {d["delivery_id"]: d for d in deliv_res["deliveries"]}
    if not deliveries:
        return {"case_id": case_id, "as_of": as_of, "secondary_reports": []}

    conn = get_connection("secondary_reports.sqlite")
    placeholders = ",".join("?" for _ in deliveries)
    rows = conn.execute(
        f"SELECT * FROM secondary_reports WHERE delivery_id IN ({placeholders}) ORDER BY report_id",
        list(deliveries.keys()),
    ).fetchall()
    conn.close()

    reports = []
    for r in rows:
        s = dict(r)
        if not is_on_or_before(s.get("reported_on"), as_of):
            continue
        d = deliveries[s["delivery_id"]]
        settled = is_settled_by(s.get("reported_on"), s.get("settles_on"), as_of)
        s["source_id"] = s["report_id"]
        s["scope_id"] = d["scope_id"]
        s["ad_id"] = d["ad_id"]
        num = s.get("numerator")
        den = s.get("denominator")
        if not settled or num is None or den is None or den == 0:
            s["status"] = "pending" if not settled or num is None else "unavailable"
            s["numerator"] = None if not settled else num
            s["value_pct"] = None
            s["meets_limit"] = None
        else:
            s["status"] = "confirmed"
            val = round(100.0 * float(num) / float(den), 2)
            s["value_pct"] = val
            if secondary_operator and secondary_limit_pct is not None:
                s["meets_limit"] = _eval_secondary(val, secondary_operator, secondary_limit_pct)
            else:
                s["meets_limit"] = None
        reports.append(s)

    return {"case_id": case_id, "as_of": as_of, "secondary_reports": reports}


def _wilson_ci_pct(k: int, n: int, z: float = 1.96) -> List[float]:
    if n <= 0:
        return [0.0, 100.0]
    p = k / n
    denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = (z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n)) / denom
    return [round(max(0.0, center - half) * 100.0, 2), round(min(1.0, center + half) * 100.0, 2)]


def compute_scope_metrics_summary(case_id: str, use_sample: bool = False) -> Dict[str, Any]:
    """Aggregate raw counts per (ad_id, scope_id) up to as_of with effective caps & uncertainty CIs.

    Provides exact raw-count-based primary & secondary metrics for LLM reasoning.
    """
    req = get_request(case_id, use_sample=use_sample)
    if "error" in req:
        return req

    as_of = req["as_of"]
    success_event = req["success_event"]
    objective = req["objective"]
    outcome_val = req.get("outcome_value_usd") or 0.0
    incentive_cost = req.get("incentive_cost_usd") or 0.0
    sec_metric = req["secondary_metric"]
    sec_op = req["secondary_operator"]
    sec_limit = req["secondary_limit_pct"]

    scopes_info = list_eligible_scopes(case_id, as_of)
    scopes_map = {s["scope_id"]: s for s in scopes_info["scopes"]}
    limits_map: Dict[tuple, List[Dict[str, Any]]] = {}
    for lim in scopes_info["ad_limits"]:
        limits_map.setdefault((lim["scope_id"], lim["ad_id"]), []).append(lim)

    deliv_res = query_delivery(case_id, as_of)
    out_res = query_outcomes(case_id, as_of, success_event=success_event)
    sec_res = query_secondary(
        case_id,
        as_of,
        secondary_operator=sec_op,
        secondary_limit_pct=sec_limit,
    )

    out_by_deliv: Dict[str, List[Dict[str, Any]]] = {}
    for o in out_res["outcome_reports"]:
        if o["event"] == success_event:
            out_by_deliv.setdefault(o["delivery_id"], []).append(o)

    sec_by_deliv: Dict[str, List[Dict[str, Any]]] = {}
    for s in sec_res["secondary_reports"]:
        if s["metric"] == sec_metric:
            sec_by_deliv.setdefault(s["delivery_id"], []).append(s)

    grouped: Dict[tuple, Dict[str, Any]] = {}
    for d in deliv_res["deliveries"]:
        key = (d["ad_id"], d["scope_id"])
        g = grouped.setdefault(
            key,
            {
                "ad_id": d["ad_id"],
                "scope_id": d["scope_id"],
                "ad_source": d["ad_source"],
                "scope_eligible": d["scope_eligible"],
                "fundable": d["fundable"],
                "delivery_ids": [],
                "spend_usd": 0.0,
                "impressions": 0,
                "clicks": 0,
                "qualifying_outcomes": 0,
                "outcome_pending": False,
                "outcome_report_ids": [],
                "sec_num": 0,
                "sec_den": 0,
                "sec_pending": False,
                "secondary_report_ids": [],
            },
        )
        g["delivery_ids"].append(d["delivery_id"])
        g["spend_usd"] += float(d["spend_usd"] or 0.0)
        g["impressions"] += int(d["impressions"] or 0)
        g["clicks"] += int(d["clicks"] or 0)

        for o in out_by_deliv.get(d["delivery_id"], []):
            g["outcome_report_ids"].append(o["report_id"])
            if o["status"] == "confirmed" and o["count"] is not None:
                g["qualifying_outcomes"] += int(o["count"])
            else:
                g["outcome_pending"] = True

        for s in sec_by_deliv.get(d["delivery_id"], []):
            g["secondary_report_ids"].append(s["report_id"])
            if s["status"] == "confirmed" and s["numerator"] is not None and s["denominator"]:
                g["sec_num"] += int(s["numerator"])
                g["sec_den"] += int(s["denominator"])
            else:
                g["sec_pending"] = True

    summaries = []
    for (ad_id, scope_id), g in sorted(grouped.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        sc = scopes_map[scope_id]
        scope_cap = sc.get("max_spend_usd")
        ad_lims = limits_map.get((scope_id, ad_id), [])
        eff_cap = float(scope_cap) if scope_cap is not None else float(req["budget_usd"])
        if not g["fundable"]:
            eff_cap = 0.0
        for lim in ad_lims:
            if lim.get("max_spend_usd") is not None:
                eff_cap = min(eff_cap, float(lim["max_spend_usd"]))

        spend = round(g["spend_usd"], 2)
        qo = g["qualifying_outcomes"]
        if g["outcome_pending"]:
            prim_val = None
            prim_status = "pending"
        elif objective == "cost_per_outcome":
            prim_val = round(spend / qo, 2) if qo > 0 else None
            prim_status = "confirmed" if qo > 0 else "unavailable"
        elif objective == "max_confirmed_outcomes":
            prim_val = qo
            prim_status = "confirmed"
        elif objective == "net_value":
            prim_val = round(qo * (outcome_val - incentive_cost) - spend, 2)
            prim_status = "confirmed"
        else:
            prim_val = None
            prim_status = "unavailable"

        if g["sec_pending"] or g["sec_den"] == 0:
            sec_val = None
            sec_status = "pending" if g["sec_pending"] else "unavailable"
            meets = None
            ci_95 = None
        else:
            sec_val = round(100.0 * g["sec_num"] / g["sec_den"], 2)
            sec_status = "confirmed"
            meets = _eval_secondary(sec_val, sec_op, sec_limit)
            ci_95 = _wilson_ci_pct(g["sec_num"], g["sec_den"])

        summaries.append(
            {
                "ad_variant_id": ad_id,
                "scope_id": scope_id,
                "region": sc.get("region"),
                "country": sc.get("country"),
                "fundable": g["fundable"],
                "effective_cap_usd": round(eff_cap, 2),
                "ad_limit_ids": [l["limit_id"] for l in ad_lims],
                "delivery_ids": g["delivery_ids"],
                "spend_usd": spend,
                "qualifying_outcomes": None if g["outcome_pending"] else qo,
                "primary": {
                    "name": objective,
                    "value": prim_val,
                    "unit": "count" if objective == "max_confirmed_outcomes" else "USD",
                    "status": prim_status,
                },
                "secondary": {
                    "name": sec_metric,
                    "value": sec_val,
                    "numerator": None if g["sec_pending"] else g["sec_num"],
                    "denominator": None if g["sec_pending"] else g["sec_den"],
                    "wilson_95_ci_pct": ci_95,
                    "unit": "percent",
                    "status": sec_status,
                    "operator": sec_op,
                    "limit": sec_limit,
                    "meets_limit": meets,
                },
                "outcome_report_ids": g["outcome_report_ids"],
                "secondary_report_ids": g["secondary_report_ids"],
            }
        )

    return {
        "case_id": case_id,
        "as_of": as_of,
        "budget_usd": req["budget_usd"],
        "summaries": summaries,
    }

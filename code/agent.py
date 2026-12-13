"""Per-case tool-calling LLM agent with deterministic validation and repair loop."""

from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from llm_client import LLMClient
from tools import (
    build_safe_fallback_plan,
    compute_scope_metrics_summary,
    get_ab_tests,
    get_brief,
    get_creative,
    get_request,
    get_video_segments,
    inspect_media,
    list_eligible_scopes,
    query_delivery,
    query_outcomes,
    query_secondary,
    run_ab_analysis,
    validate_plan,
)

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"

TOOL_SCHEMAS: List[Dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "get_request",
            "description": "Retrieve the marketing request row (question, as_of, budget_usd, objective, secondary_metric, limit) for case_id.",
            "parameters": {
                "type": "object",
                "properties": {"case_id": {"type": "string"}},
                "required": ["case_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_brief",
            "description": "Retrieve the campaign brief markdown for campaign_id.",
            "parameters": {
                "type": "object",
                "properties": {"campaign_id": {"type": "string"}},
                "required": ["campaign_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_eligible_scopes",
            "description": "List all scopes for case_id (marking eligible vs ineligible/closed) and active ad_limits <= as_of.",
            "parameters": {
                "type": "object",
                "properties": {
                    "case_id": {"type": "string"},
                    "as_of": {"type": "string"},
                },
                "required": ["case_id", "as_of"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "compute_scope_metrics_summary",
            "description": "Aggregate raw delivery, outcome, and secondary counts per (ad_id, scope_id) up to as_of, with effective caps and Wilson 95% CI.",
            "parameters": {
                "type": "object",
                "properties": {"case_id": {"type": "string"}},
                "required": ["case_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "query_delivery",
            "description": "Query delivery_report rows for case_id with delivery_date <= as_of.",
            "parameters": {
                "type": "object",
                "properties": {
                    "case_id": {"type": "string"},
                    "as_of": {"type": "string"},
                    "scope_id": {"type": "string"},
                    "ad_id": {"type": "string"},
                },
                "required": ["case_id", "as_of"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "query_outcomes",
            "description": "Query outcome_reports for case_id with reported_on <= as_of (enforcing pending status if unsettled).",
            "parameters": {
                "type": "object",
                "properties": {
                    "case_id": {"type": "string"},
                    "as_of": {"type": "string"},
                    "scope_id": {"type": "string"},
                    "ad_id": {"type": "string"},
                    "success_event": {"type": "string"},
                },
                "required": ["case_id", "as_of"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "query_secondary",
            "description": "Query secondary_reports for case_id with reported_on <= as_of (enforcing pending status if unsettled).",
            "parameters": {
                "type": "object",
                "properties": {
                    "case_id": {"type": "string"},
                    "as_of": {"type": "string"},
                    "scope_id": {"type": "string"},
                    "ad_id": {"type": "string"},
                    "secondary_operator": {"type": "string"},
                    "secondary_limit_pct": {"type": "number"},
                },
                "required": ["case_id", "as_of"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_ab_tests",
            "description": "Retrieve completed A/B comparisons linked to case_id deliveries with reported_on <= as_of.",
            "parameters": {
                "type": "object",
                "properties": {
                    "case_id": {"type": "string"},
                    "as_of": {"type": "string"},
                    "success_event": {"type": "string"},
                    "secondary_metric": {"type": "string"},
                },
                "required": ["case_id", "as_of"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_ab_analysis",
            "description": "Run two-proportion z-test and Fisher's exact test with lift, 95% CI, and sample-size check.",
            "parameters": {
                "type": "object",
                "properties": {
                    "arm_a_successes": {"type": "integer"},
                    "arm_a_total": {"type": "integer"},
                    "arm_b_successes": {"type": "integer"},
                    "arm_b_total": {"type": "integer"},
                    "arm_a_spend_usd": {"type": "number"},
                    "arm_b_spend_usd": {"type": "number"},
                },
                "required": ["arm_a_successes", "arm_a_total", "arm_b_successes", "arm_b_total"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_creative",
            "description": "Fetch ad copy, CTA, ad_source, brand, and media_path from ads.sqlite.",
            "parameters": {
                "type": "object",
                "properties": {
                    "campaign_id": {"type": "string"},
                    "ad_id": {"type": "string"},
                    "include_peer": {"type": "boolean"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_video_segments",
            "description": "Query video_segment_metrics for case_id with reported_on <= as_of.",
            "parameters": {
                "type": "object",
                "properties": {
                    "case_id": {"type": "string"},
                    "as_of": {"type": "string"},
                    "ad_id": {"type": "string"},
                    "delivery_id": {"type": "string"},
                },
                "required": ["case_id", "as_of"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "inspect_media",
            "description": "Inspect an ad's image or video keyframes using the VLM.",
            "parameters": {
                "type": "object",
                "properties": {
                    "ad_id": {"type": "string"},
                    "focus_question": {"type": "string"},
                },
                "required": ["ad_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "validate_plan",
            "description": "Validate a draft plan dict against budget, eligibility, caps, secondary limit, and citations.",
            "parameters": {
                "type": "object",
                "properties": {
                    "case_id": {"type": "string"},
                    "plan": {"type": "object"},
                },
                "required": ["case_id", "plan"],
            },
        },
    },
]


def _extract_json(text: str) -> Dict[str, Any]:
    text = re.sub(r"<thought>.*?</thought>", "", text, flags=re.DOTALL).strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, flags=re.DOTALL)
        if m:
            return json.loads(m.group(0))
        raise


def _dispatch_tool(
    name: str,
    args: Dict[str, Any],
    use_sample: bool,
    llm_client: LLMClient,
) -> Any:
    try:
        if name == "get_request":
            return get_request(case_id=args["case_id"], use_sample=use_sample)
        if name == "get_brief":
            return get_brief(campaign_id=args["campaign_id"])
        if name == "list_eligible_scopes":
            return list_eligible_scopes(case_id=args["case_id"], as_of=args.get("as_of"))
        if name == "compute_scope_metrics_summary":
            return compute_scope_metrics_summary(case_id=args["case_id"], use_sample=use_sample)
        if name == "query_delivery":
            return query_delivery(**args)
        if name == "query_outcomes":
            return query_outcomes(**args)
        if name == "query_secondary":
            return query_secondary(**args)
        if name == "get_ab_tests":
            return get_ab_tests(**args)
        if name == "run_ab_analysis":
            return run_ab_analysis(**args)
        if name == "get_creative":
            return get_creative(**args)
        if name == "get_video_segments":
            return get_video_segments(**args)
        if name == "inspect_media":
            return inspect_media(
                ad_id=args["ad_id"],
                focus_question=args.get("focus_question"),
                vlm_client=llm_client,
            )
        if name == "validate_plan":
            return validate_plan(case_id=args["case_id"], plan=args["plan"], use_sample=use_sample)
        return {"error": f"Unknown tool: {name}"}
    except Exception as e:
        return {"error": f"Tool {name} failed with args {args}: {e}"}


def run_case(
    case_id: str,
    llm_client: LLMClient,
    use_sample: bool = False,
    max_turns: int = 12,
) -> Dict[str, Any]:
    """Run the full tool-calling + validation + repair loop for a single case."""
    t_start = time.perf_counter()
    system_prompt = (PROMPTS_DIR / "system.md").read_text(encoding="utf-8")
    repair_template = (PROMPTS_DIR / "repair.md").read_text(encoding="utf-8")

    messages: List[Dict[str, Any]] = [
        {"role": "system", "content": system_prompt},
        {
            "role": "user",
            "content": f"Solve marketing request `{case_id}`. Retrieve all relevant evidence, verify with `validate_plan`, and return ONLY the final JSON object.",
        },
    ]

    trace_steps: List[Dict[str, Any]] = []
    usage_calls: List[Dict[str, Any]] = []
    plan: Optional[Dict[str, Any]] = None
    fallback_used = False

    for turn in range(max_turns):
        msg, u = llm_client.chat(messages=messages, tools=TOOL_SCHEMAS, temperature=0.0)
        usage_calls.append({"stage": "agent", "turn": turn, **u})
        messages.append(msg)

        tool_calls = msg.get("tool_calls") or []
        if not tool_calls:
            content = msg.get("content") or ""
            try:
                plan = _extract_json(content)
                break
            except Exception as e:
                messages.append(
                    {
                        "role": "user",
                        "content": f"Your response was not valid JSON ({e}). Return ONLY the valid JSON object.",
                    }
                )
                continue

        for tc in tool_calls:
            fn_name = tc["function"]["name"]
            try:
                fn_args = json.loads(tc["function"].get("arguments") or "{}")
            except Exception:
                fn_args = {}
            res = _dispatch_tool(fn_name, fn_args, use_sample=use_sample, llm_client=llm_client)
            res_str = json.dumps(res, ensure_ascii=False)
            trace_steps.append(
                {
                    "turn": turn,
                    "tool": fn_name,
                    "args": fn_args,
                    "result": res,
                }
            )
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc["id"],
                    "content": res_str,
                }
            )

    # Deterministic validation + up to 2 repair rounds
    val_res = {"valid": False, "errors": ["Agent did not produce a JSON plan."]}
    if plan is not None:
        val_res = validate_plan(case_id, plan, use_sample=use_sample)

    for repair_round in range(2):
        if val_res["valid"]:
            break
        err_text = "\n".join(f"- {e}" for e in val_res["errors"])
        messages.append({"role": "user", "content": repair_template.format(errors=err_text)})
        msg, u = llm_client.chat(messages=messages, tools=None, temperature=0.0)
        usage_calls.append({"stage": f"repair_{repair_round+1}", **u})
        messages.append(msg)
        try:
            plan = _extract_json(msg.get("content") or "")
            val_res = validate_plan(case_id, plan, use_sample=use_sample)
        except Exception as e:
            val_res = {"valid": False, "errors": [f"Repair JSON parse error: {e}"]}

    if not val_res["valid"] or plan is None:
        plan = build_safe_fallback_plan(case_id, use_sample=use_sample)
        val_res = validate_plan(case_id, plan, use_sample=use_sample)
        fallback_used = True

    total_in = sum(c["input_tokens"] for c in usage_calls)
    total_out = sum(c["output_tokens"] for c in usage_calls)
    total_cost = round(sum(c["cost_usd"] for c in usage_calls), 6)
    latency_ms = round((time.perf_counter() - t_start) * 1000, 1)

    return {
        "case_id": case_id,
        "plan": plan,
        "validation": val_res,
        "fallback_used": fallback_used,
        "trace": {
            "case_id": case_id,
            "model": llm_client.model,
            "provider": llm_client.provider,
            "fallback_used": fallback_used,
            "validation": val_res,
            "tool_calls": trace_steps,
            "usage_calls": usage_calls,
            "total_input_tokens": total_in,
            "total_output_tokens": total_out,
            "total_cost_usd": total_cost,
            "latency_ms": latency_ms,
            "plan": plan,
        },
    }


def run_case_single_pass(
    case_id: str,
    llm_client: LLMClient,
    use_sample: bool = False,
) -> Dict[str, Any]:
    """Single-pass evidence-grounded LLM decision + deterministic validation/repair (for fast local inference)."""
    t_start = time.perf_counter()
    system_prompt = (PROMPTS_DIR / "system.md").read_text(encoding="utf-8")
    repair_template = (PROMPTS_DIR / "repair.md").read_text(encoding="utf-8")

    req = get_request(case_id, use_sample=use_sample)
    as_of = req.get("as_of", "")
    cid = req.get("campaign_id", "")
    brief = get_brief(cid)
    scopes = list_eligible_scopes(case_id, as_of)
    summary = compute_scope_metrics_summary(case_id, use_sample=use_sample)
    ab = get_ab_tests(case_id, as_of, req.get("success_event"), req.get("secondary_metric"))
    creatives = get_creative(campaign_id=cid, include_peer=True)
    segs = get_video_segments(case_id, as_of)

    trace_steps = [
        {"turn": 0, "tool": "get_request", "args": {"case_id": case_id}, "result": req},
        {"turn": 0, "tool": "get_brief", "args": {"campaign_id": cid}, "result": brief},
        {"turn": 0, "tool": "list_eligible_scopes", "args": {"case_id": case_id, "as_of": as_of}, "result": scopes},
        {"turn": 0, "tool": "compute_scope_metrics_summary", "args": {"case_id": case_id}, "result": summary},
        {"turn": 0, "tool": "get_ab_tests", "args": {"case_id": case_id, "as_of": as_of}, "result": ab},
        {"turn": 0, "tool": "get_creative", "args": {"campaign_id": cid}, "result": creatives},
        {"turn": 0, "tool": "get_video_segments", "args": {"case_id": case_id, "as_of": as_of}, "result": segs},
    ]

    # Compact evidence bundle for fast local context
    evidence = {
        "request": req,
        "brief_excerpt": (brief.get("content") or "")[:800],
        "scopes": [
            {k: s[k] for k in ("scope_id", "region", "country", "is_eligible", "is_closed", "max_spend_usd") if k in s}
            for s in scopes.get("scopes", [])
        ],
        "ad_limits": scopes.get("ad_limits", []),
        "metrics_summary": summary.get("summaries", []),
        "ab_tests": ab.get("ab_tests", []),
        "creatives": [
            {k: a[k] for k in ("ad_id", "ad_source", "brand", "ad_copy", "cta", "media_type") if k in a}
            for a in creatives.get("ads", [])
        ],
        "video_segments": segs.get("segments", [])[:6],
    }

    messages: List[Dict[str, Any]] = [
        {"role": "system", "content": system_prompt},
        {
            "role": "user",
            "content": (
                f"Solve `{case_id}` using ONLY the retrieved evidence below. "
                "Output ONLY the final valid JSON object (no markdown fences).\n\n"
                + json.dumps(evidence, ensure_ascii=False)
            ),
        },
    ]

    usage_calls: List[Dict[str, Any]] = []
    plan: Optional[Dict[str, Any]] = None
    fallback_used = False

    msg, u = llm_client.chat(
        messages=messages,
        tools=None,
        temperature=0.0,
        response_format={"type": "json_object"},
    )
    usage_calls.append({"stage": "agent_single_pass", **u})
    messages.append(msg)
    try:
        plan = _extract_json(msg.get("content") or "")
    except Exception:
        plan = None

    val_res = {"valid": False, "errors": ["Agent did not produce valid JSON."]}
    if plan is not None:
        val_res = validate_plan(case_id, plan, use_sample=use_sample)

    if not val_res["valid"]:
        err_text = "\n".join(f"- {e}" for e in val_res["errors"])
        messages.append({"role": "user", "content": repair_template.format(errors=err_text)})
        msg, u = llm_client.chat(
            messages=messages,
            tools=None,
            temperature=0.0,
            response_format={"type": "json_object"},
        )
        usage_calls.append({"stage": "repair_1", **u})
        try:
            plan = _extract_json(msg.get("content") or "")
            val_res = validate_plan(case_id, plan, use_sample=use_sample)
        except Exception as e:
            val_res = {"valid": False, "errors": [f"Repair JSON parse error: {e}"]}

    if not val_res["valid"] or plan is None:
        plan = build_safe_fallback_plan(case_id, use_sample=use_sample)
        val_res = validate_plan(case_id, plan, use_sample=use_sample)
        fallback_used = True

    total_in = sum(c["input_tokens"] for c in usage_calls)
    total_out = sum(c["output_tokens"] for c in usage_calls)
    total_cost = round(sum(c["cost_usd"] for c in usage_calls), 6)
    latency_ms = round((time.perf_counter() - t_start) * 1000, 1)

    return {
        "case_id": case_id,
        "plan": plan,
        "validation": val_res,
        "fallback_used": fallback_used,
        "trace": {
            "case_id": case_id,
            "model": llm_client.model,
            "provider": llm_client.provider,
            "fallback_used": fallback_used,
            "validation": val_res,
            "tool_calls": trace_steps,
            "usage_calls": usage_calls,
            "total_input_tokens": total_in,
            "total_output_tokens": total_out,
            "total_cost_usd": total_cost,
            "latency_ms": latency_ms,
            "plan": plan,
        },
    }

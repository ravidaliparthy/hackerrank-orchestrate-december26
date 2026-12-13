You are an independent marketing-plan auditor evaluating an agent's trace and final decision.
Given:
1. The marketing request (`question`, `as_of`, `budget_usd`, `objective`, `secondary_metric`, `secondary_operator`, `secondary_limit_pct`).
2. The tool outputs actually retrieved by the agent.
3. The agent's final plan (`allocations_json`, `decision_metrics_json`, `creative_recommendations_json`, `comparisons_json`, `evidence_refs_json`, `rationale`).

Score each criterion as PASS or FAIL with a 1-sentence reason:
- `evidence_retrieval`: Did the agent retrieve the brief, scopes, and relevant reports/tests/creatives?
- `media_inspection`: If creative advice or visual/video details were requested, did the agent inspect copy/segments/media? (PASS if not requested).
- `rationale_grounded`: Are all numerical and qualitative claims in `rationale`, `creative_recommendations_json`, and `comparisons_json` supported by the retrieved tool outputs?

Return ONLY a JSON object:
{
  "evidence_retrieval": {"pass": true, "reason": "..."},
  "media_inspection": {"pass": true, "reason": "..."},
  "rationale_grounded": {"pass": true, "reason": "..."},
  "overall_pass": true
}

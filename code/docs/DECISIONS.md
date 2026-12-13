# Architecture & Design Decisions

## Key Choices

1. **LLM-Driven Tool Loop + Deterministic Validator**:
   - The LLM (`code/agent.py`) performs all reasoning, prioritization, creative/test synthesis, and rationale writing via typed tools (`code/tools/`).
   - Deterministic code is strictly limited to data retrieval (`as_of`-enforced), statistical computation (`run_ab_analysis`), raw-count aggregation (`compute_scope_metrics_summary`), and invariant verification (`validate_plan`).
2. **Unified OpenAI-Compatible `httpx` Client (`code/llm_client.py`)**:
   - Avoids heavy SDK version conflicts while supporting OpenAI, Gemini (OpenAI-compatible endpoint), and OpenRouter with identical tool-calling, VLM vision, retry/backoff, and on-disk prompt-hash caching.
3. **Strict `as_of` & `settles_on` Enforcement**:
   - Any outcome or secondary report with `reported_on > as_of`, `count/numerator IS NULL`, or `settles_on > as_of` is masked as `status: "pending"` and `value: null` at the tool boundary so the LLM cannot leak future or unsettled numbers.
4. **What Was Rejected**:
   - Pure deterministic allocation: rejected per rules and because requests require synthesizing A/B tests, creative copy/video timestamps, and nuanced rationale.
   - Uncached sequential execution: rejected because 500 cases x ~5 turns would exceed time/budget; replaced with 16-worker concurrency + prompt-hash cache + `--resume`.
5. **Known Limitations**:
   - Video inspection (`inspect_media`) samples 5 evenly spaced keyframes via OpenCV rather than full-frame audio/video streaming; segment-level engagement still relies on `video_segment_metrics.sqlite`.
   - Cost estimates in `usage_report.md` use static per-1M-token pricing tables.
6. **AI vs. Human Review**:
   - AI drafted the tool schemas, prompt templates, agent loop, and evaluator scaffolding; human/senior-engineer review verified SQLite schemas, `net_value` and `ad_limits` edge cases, and `sample_output.csv` validation (37/37 pass).

# HackerRank Orchestrate Dec 2026 — Campaign Budget Allocation Agent

## Setup

1. Python 3.9+ with dependencies in `code/requirements.txt`:
   ```bash
   pip install -r code/requirements.txt
   ```
2. Copy `code/.env.example` to `.env` at the repository root (or `code/.env`) and set one API key (`OPENAI_API_KEY`, `GEMINI_API_KEY`, or `OPENROUTER_API_KEY`).

## Reproducing `output.csv`

Run from the repository root:

```bash
# Optional: 37-case sample sanity check
python code/main.py --sample --workers 16 --output sample_run_output.csv

# Full 500-case scored run (with resume & on-disk prompt-hash cache)
python code/main.py --workers 16 --resume --output output.csv
```

Flags: `--sample`, `--case-ids`, `--limit`, `--resume`, `--model`, `--workers`, `--output`.

## Running the Evaluator

```bash
python code/evaluator/main.py --csv output.csv --judge --judge-limit 100
```

This generates `code/evaluation/evaluation.md` (programmatic + trace + LLM-judge verdicts for all 500 cases) and `code/evaluation/usage_report.md` (model calls, tokens, cost, cache hits, retries).

## How the Agent & Evaluator Work

- **Retrieval & Cutoff**: All SQLite tools in `code/tools/` enforce `<= as_of` on `delivery_date`, `reported_on`, `effective_on`, and `settles_on`. Pending/unsettled metrics are returned as `null` with `status: "pending"`.
- **A/B Comparisons**: `get_ab_tests` pools arm counts/spend across deliveries; `run_ab_analysis` computes two-proportion z-test, Fisher's exact test, lift, and 95% CI.
- **Creatives & VLM**: `get_creative` and `get_video_segments` retrieve copy, CTAs, and segment drop-off/CTR; `inspect_media` extracts keyframes (for `.mp4`) or images and calls the VLM with disk caching.
- **Validation & Repair**: `validate_plan` deterministically checks schema, budget reconciliation, scope eligibility, caps, `ad_limits`, secondary limits, and citation resolution. Failed drafts enter up to 2 LLM repair rounds, falling back to `build_safe_fallback_plan` only if repair fails.
- **Nondeterminism**: All LLM calls use `temperature=0.0` and an on-disk prompt-hash cache (`code/.cache/llm/`), though minor provider-side nondeterminism can still occur on uncached runs.

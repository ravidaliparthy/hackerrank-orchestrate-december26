# Are the Campaigns Working? — LLM-Driven Campaign Budget Allocation Agent

> **HackerRank Orchestrate · December 2026**
> An evidence-grounded, tool-calling LLM + Vision-Language (VLM) agent with strict temporal-cutoff enforcement, statistical A/B testing, and deterministic plan validation for multi-market marketing budget allocation.

---

## Table of Contents

1. [What This Project Does (Beginner Overview)](#1-what-this-project-does-beginner-overview)
2. [System Architecture](#2-system-architecture)
3. [Data Model & Join Relationships](#3-data-model--join-relationships)
4. [Temporal Leakage & Guardrail Design](#4-temporal-leakage--guardrail-design)
5. [Theoretical & Mathematical Foundations](#5-theoretical--mathematical-foundations)
6. [End-to-End Agent Execution Flow](#6-end-to-end-agent-execution-flow)
7. [Repository Structure](#7-repository-structure)
8. [Quick Start & Setup](#8-quick-start--setup)
9. [Running the Agent & Evaluator](#9-running-the-agent--evaluator)
10. [Evaluation Results & Telemetry](#10-evaluation-results--telemetry)
11. [Packaging & Submission](#11-packaging--submission)

---

## 1. What This Project Does (Beginner Overview)

Imagine a marketing agency managing **30 client campaigns**. Each client asks a specific question on a decision date (`as_of`), such as:
- *"I have \$180 left. Which ads and cities should I fund to get the cheapest fulfilled orders while keeping 7-day app uninstalls at or below 10%?"*
- *"Should I trust this A/B test, or propose a new video-opening test with exact timestamps?"*

**Why this is hard (and why simple scripts fail):**
1. **Clicks lie**: An ad with the most clicks might have high return/uninstall rates or zero fulfilled orders.
2. **Future data leaks**: Some reports are published *after* `as_of`, or their review window (`settles_on`) hasn't closed yet. Using unsettled data is temporal leakage.
3. **Hidden limits**: A city (`case_scopes`) might be ineligible or capped at \$77, and a specific ad (`ad_limits`) might have a \$0 hard stop in that city.
4. **Peer ads**: Competitor/peer ads exist in the catalog for benchmarking—funding one is an automatic failure.
5. **Visual & video context**: Sometimes the decision depends on what is actually shown in an image or at a specific timestamp (`00:03–00:04`) in a video.

This repository solves the problem using a **hybrid neuro-symbolic architecture**:
- **The LLM + VLM** reasons over retrieved evidence, interprets nuances in the client's question, analyzes A/B tests, inspects creatives, and drafts the JSON media plan.
- **Deterministic Python tools** enforce `as_of` date cutoffs, compute exact raw-count metrics and statistical tests, and validate every mathematical and business invariant before a single row is written to `output.csv`.

---

## 2. System Architecture

```mermaid
flowchart TB
    Req["marketing_requests.csv (500 requests)"] --> CLI["code/main.py (16-Worker CLI + --resume)"]
    CLI --> Agent["code/agent.py (Tool-Calling Loop, temp=0)"]

    subgraph Tools["Typed Retrieval & Analysis Layer (code/tools/)"]
        T1["retrieval_tools.py (as_of-enforced SQLite queries)"]
        T2["ab_tools.py (Pooled arms + z-test / Fisher exact)"]
        T3["creative_tools.py (Copy + Video Segments + VLM Keyframes)"]
        T4["validator.py (Deterministic Invariant Checker + Safe Fallback)"]
    end

    subgraph Data["Read-Only Dataset (dataset/)"]
        D1[("8 SQLite DBs")]
        D2["30 Campaign Briefs (.md)"]
        D3["Media Assets (.jpg / .png / .mp4)"]
    end

    Agent <-->|"Tool Calls & JSON"| Tools
    Tools <-->|"Read-Only Queries"| Data
    Agent <-->|"OpenAI / Gemini / OpenRouter / Ollama"| LLM["code/llm_client.py (Backoff + Prompt-Hash Cache)"]

    Agent -->|"Draft JSON Plan"| T4
    T4 -->|"Valid"| Out["output.csv + code/traces/*.json"]
    T4 -->|"Invalid (max 2 rounds)"| Agent

    Out --> Eval["code/evaluator/main.py (Programmatic + Trace + LLM Judge)"]
    Eval --> Reports["code/evaluation/evaluation.md & usage_report.md"]
```

### Design Principle: Separation of Concerns

| Layer | Responsibility | Never Does |
| --- | --- | --- |
| **Retrieval Tools** (`code/tools/`) | Enforce `<= as_of`, aggregate raw counts, run Fisher/z-test, extract video keyframes | Never decides which ad to fund |
| **LLM + VLM Agent** (`code/agent.py`) | Interprets client objective, synthesizes A/B & creative evidence, drafts plan & rationale | Never accesses raw SQLite directly |
| **Validator** (`code/tools/validator.py`) | Verifies budget sum, eligibility, caps, secondary limit, citations, schema | Never fabricates creative or test claims |

---

## 3. Data Model & Join Relationships

All evidence is joined cleanly without averaging ratios across deliveries:

```mermaid
erDiagram
    MARKETING_REQUESTS ||--o{ CASE_SCOPES : "case_id"
    MARKETING_REQUESTS }o--|| CAMPAIGN_BRIEFS : "campaign_id"
    CASE_SCOPES ||--o{ DELIVERY_REPORT : "scope_id"
    CASE_SCOPES ||--o{ AD_LIMITS : "scope_id"
    ADS ||--o{ DELIVERY_REPORT : "ad_id"
    ADS ||--o{ AD_LIMITS : "ad_id"
    DELIVERY_REPORT ||--o{ OUTCOME_REPORTS : "delivery_id"
    DELIVERY_REPORT ||--o{ SECONDARY_REPORTS : "delivery_id"
    DELIVERY_REPORT ||--o{ VIDEO_SEGMENT_METRICS : "delivery_id"
    DELIVERY_REPORT ||--o{ AB_TESTS : "delivery_id"
```

### Dataset Inventory

| Source | Rows / Files | Key Role |
| --- | ---: | --- |
| `dataset/marketing_requests.csv` | 500 | Scored requests (`case_id`, `as_of`, `budget_usd`, `objective`, `secondary_metric`, `secondary_limit_pct`) |
| `dataset/sample_marketing_requests.csv` | 37 | Sample requests with worked solutions in `sample_output.csv` |
| `dataset/campaign_briefs/*.md` | 30 | Narrative campaign goals, attribution windows, and audience rules |
| `case_scopes.sqlite` | 1,239 | Markets, audiences, placements, `eligible` (`1`/`0`/`NULL`), and scope `max_spend_usd` |
| `ad_limits.sqlite` | 792 | Ad-specific spend overrides (`effective_on`, `reported_on`, `reason`) |
| `ads.sqlite` & `media/` | 221 | `ad_copy`, `cta`, `media_path`, `ad_source` (`207` `campaign`, `14` `peer`) |
| `delivery_report.sqlite` | 2,155 | `delivery_date`, `spend_usd`, `impressions`, `clicks`, `video_starts` |
| `outcome_reports.sqlite` | 4,571 | `funnel` (2,289) & `outcome` (2,282) counts (`62` pending with `settles_on`) |
| `secondary_reports.sqlite` | 2,193 | `numerator`, `denominator`, `window_days` (`77` pending with `settles_on`) |
| `ab_tests.sqlite` | 210 | 98 A/B comparisons (`comparison_id`, `arm_id`, `changed_element`, `held_fixed`) |
| `video_segment_metrics.sqlite` | 594 | Timestamped playback drop-off and `cta_clicks` per video segment |

---

## 4. Temporal Leakage & Guardrail Design

A major pitfall in historical marketing datasets is **reading the future**. Our retrieval layer enforces strict cutoff rules at query time:

```mermaid
flowchart LR
    Row["Database Row"] --> C1{"reported_on <= as_of?"}
    C1 -->|"No"| Drop["Excluded (Invisible to Agent)"]
    C1 -->|"Yes"| C2{"count/numerator IS NULL OR settles_on > as_of?"}
    C2 -->|"Yes"| Pend["Masked as status='pending', value=null"]
    C2 -->|"No"| Conf["status='confirmed', exact value computed"]
```

- **Why this matters**: If a 7-day uninstall report settles on `2026-06-08` and `as_of` is `2026-06-05`, the agent sees `value: null, status: "pending"` and `meets_limit: null`. The deterministic validator **blocks any allocation** to a variant whose secondary metric is `pending` or `false`.
- **Effective Spend Cap**: For any `(ad_id, scope_id)`, the maximum allowed allocation is:
  $$\text{effective\_cap} = \min(\text{scope.max\_spend\_usd},\ \text{ad\_limit.max\_spend\_usd})$$
  and is forced to `0` if `scope.eligible != 1`, `scope.max_spend_usd == 0`, or `ad.ad_source != "campaign"`.

---

## 5. Theoretical & Mathematical Foundations

This system combines **statistical inference**, **uncertainty quantification**, **constrained optimization**, and **neuro-symbolic verification** so that every budget decision is mathematically sound, reproducible, and auditable rather than heuristic.

### 5.1 Ratio Aggregation & Avoiding Simpson's Paradox
When an ad runs across multiple deliveries $i \in \{1, \dots, k\}$ within a scope or A/B arm, **averaging ratios** ($\frac{1}{k}\sum_{i=1}^k \frac{x_i}{n_i}$) implicitly weights each delivery equally regardless of volume, introducing severe bias when sample sizes $n_i$ or spends $s_i$ differ.

Instead, our retrieval layer (`compute_scope_metrics_summary` and `get_ab_tests`) strictly **pools raw numerators and denominators first**, then divides once:

$$\text{CPA}_{\text{pooled}} = \frac{\sum_{i=1}^k \text{spend}_i}{\sum_{i=1}^k \text{outcomes}_i}, \qquad \hat{p}_{\text{secondary}} = \frac{\sum_{i=1}^k \text{numerator}_i}{\sum_{i=1}^k \text{denominator}_i} \times 100\%$$

**Why this prevents Simpson's Paradox:** Suppose Delivery 1 has $1/5 = 20\%$ failure rate and Delivery 2 has $1/95 = 1.05\%$ failure rate. The naive average of ratios is $\frac{20\% + 1.05\%}{2} = 10.53\%$ (failing a $10\%$ limit), whereas the true pooled rate across the combined cohort is $\frac{2}{100} = 2.00\%$ (easily passing).

### 5.2 Primary Objective Formulations & Economic Rules
Each marketing request specifies one of three economic objectives over a candidate $(v, s)$ (ad variant $v$, scope $s$):

1. **Cost per Outcome (`cost_per_outcome`)**: Minimize acquisition cost per confirmed qualifying outcome:
   $$\text{CPA}(v, s) = \begin{cases} \dfrac{\text{Spend}_{v,s}}{\text{Outcomes}_{v,s}} & \text{if } \text{Outcomes}_{v,s} > 0 \\ \text{null (unavailable)} & \text{if } \text{Outcomes}_{v,s} = 0 \end{cases}$$
2. **Maximize Confirmed Outcomes (`max_confirmed_outcomes`)**: Maximize total confirmed outcomes $\sum_{v,s} \text{Outcomes}_{v,s}$ subject to spend caps and secondary limits.
3. **Net Contribution (`net_value`)**: Maximize economic profit after unit value and per-order incentive costs:
   $$\text{NetValue}(v, s) = \text{Outcomes}_{v,s} \times (\text{outcome\_value\_usd} - \text{incentive\_cost\_usd}) - \text{Spend}_{v,s}$$
   For **full-budget reservation blocks** (where the client must choose at most one alternative at price $B$), projected whole outcomes are $\left\lfloor B \times \frac{\text{Outcomes}_{v,s}}{\text{Spend}_{v,s}} \right\rfloor$, and the placement is left unallocated if $\text{NetValue} \le 0$.

### 5.3 Uncertainty Quantification (Wilson Score vs. Wald Interval)
In marketing cohorts with small denominators (e.g., $n = 25$ reviewed installs), a point estimate like $\hat{p} = 1/25 = 4.0\%$ has substantial sampling uncertainty.

A naive **Wald interval** ($\hat{p} \pm z\sqrt{\frac{\hat{p}(1-\hat{p})}{n}}$) breaks down near $0\%$ or $100\%$—for example, $0/20 = 0\%$ produces a $[0\%, 0\%]$ interval, falsely implying zero uncertainty. Therefore, `compute_scope_metrics_summary` computes a **95% Wilson Score Confidence Interval**:

$$\text{CI}_{95\%} = \frac{\hat{p} + \frac{z^2}{2n} \pm z\sqrt{\frac{\hat{p}(1-\hat{p})}{n} + \frac{z^2}{4n^2}}}{1 + \frac{z^2}{n}}, \qquad z = \Phi^{-1}(0.975) \approx 1.96$$

**Bayesian Interpretation:** The Wilson center $\frac{k + z^2/2}{n + z^2}$ acts like a **Beta-Binomial shrinkage estimator** with a $\text{Beta}(z^2/2, z^2/2) \approx \text{Beta}(1.92, 1.92)$ prior, pulling extreme $0\%$ or $100\%$ rates smoothly toward $50\%$ when $n$ is tiny while converging to $\hat{p}$ as $n \to \infty$. This allows the agent to see when a variant sits close to the secondary limit ceiling and spread budget or flag risk accordingly.

### 5.4 A/B Hypothesis Testing, Power, & Confounding
For completed A/B comparisons (`ab_tools.py`), `run_ab_analysis` evaluates whether differences between Control ($A$) and Treatment ($B$) reflect true causal lift rather than sampling noise:

1. **Pooled Two-Proportion Z-Test**: Tests $H_0: p_A = p_B$ against $H_1: p_A \neq p_B$ using the pooled proportion $\hat{p} = \frac{k_A + k_B}{n_A + n_B}$:
   $$Z = \frac{\hat{p}_B - \hat{p}_A}{\sqrt{\hat{p}(1-\hat{p})\left(\frac{1}{n_A} + \frac{1}{n_B}\right)}}, \qquad p_{\text{z}} = 2\bigl(1 - \Phi(|Z|)\bigr)$$
2. **Fisher's Exact Test**: Computes the exact hypergeometric $p$-value from the $2 \times 2$ contingency table without relying on normal approximations, remaining exact even when cell counts are small ($n < 30$):
   $$p_{\text{Fisher}} = \sum_{\text{extreme}} \frac{\binom{k_A + k_B}{k_A}\binom{(n_A - k_A) + (n_B - k_B)}{n_A - k_A}}{\binom{n_A + n_B}{n_A}}$$
3. **Unpooled 95% Confidence Interval for Lift**: Quantifies the plausible range of the true difference $\Delta = p_B - p_A$:
   $$\text{CI}_{95\%}(\Delta) = (\hat{p}_B - \hat{p}_A) \pm 1.96 \sqrt{\frac{\hat{p}_A(1-\hat{p}_A)}{n_A} + \frac{\hat{p}_B(1-\hat{p}_B)}{n_B}}$$
4. **Equal-Exposure & Power Diagnostics**:
   - **Spend Balance**: Checks $\frac{\min(\text{Spend}_A, \text{Spend}_B)}{\max(\text{Spend}_A, \text{Spend}_B)} \ge 0.90$ to detect exposure confounding.
   - **Statistical Power**: Flags tests with $\min(n_A, n_B) < 30$ or non-significant small effects as `underpowered_or_inconclusive`. By standard two-proportion power analysis ($\alpha=0.05, 1-\beta=0.80$), detecting a lift $\Delta$ requires roughly $n \approx \frac{16 \bar{p}(1-\bar{p})}{\Delta^2}$ observations per arm.
   - **Attribution Isolation**: A specific creative element (e.g., "cup count") is credited *only* when the test holds all other variables (flavor, copy, CTA, audience, placement, dates, spend) fixed; multi-variable changes are reported as full-variant comparisons and paired with a proposed single-variable follow-up test.

### 5.5 Constrained Budget Allocation & Neuro-Symbolic Verification
Formally, the budget allocation step is a **constrained resource allocation / bounded knapsack problem**:

- **Decision Variables**: $a_{v,s} \ge 0$ (USD allocated to variant $v$ in scope $s$) and $u \ge 0$ (unallocated budget).
- **Hard Invariants**:
  1. **Exact Budget Conservation**: $\sum_{v,s} a_{v,s} + u = B$ (to within $\$0.01$).
  2. **Eligibility & Peer Exclusion**: $a_{v,s} = 0$ if $\text{eligible}(s) \neq 1$, $\text{closed}(s) = \text{true}$, or $\text{ad\_source}(v) \neq \text{"campaign"}$.
  3. **Secondary Metric Gate**: $a_{v,s} = 0$ unless the secondary report is `confirmed` by `as_of` and satisfies `meets_limit == true` under the request's operator ($\le$ or $\ge$).
  4. **Hierarchical Spend Caps**:
     $$\sum_v a_{v,s} \le \text{scope.max\_spend\_usd}(s), \qquad a_{v,s} \le \min\bigl(\text{scope.max\_spend\_usd}(s),\ \text{ad\_limit.max\_spend\_usd}(v, s)\bigr)$$
  5. **Temporal Soundness**: Every cited `source_id` must exist in the dataset and satisfy $\text{date}(\text{source\_id}) \le \text{as\_of}$.

**Why Neuro-Symbolic Architecture?**
Pure mathematical optimizers cannot read unstructured campaign briefs, interpret visual video frames, or design controlled A/B tests; conversely, pure LLMs can occasionally miscalculate totals or overlook a $\$0$ `ad_limit`. By pairing an **LLM/VLM planner** ($\text{Agent}$) with a **deterministic constraint verifier** ($\text{Validator}$) and bounded repair loop ($\text{Agent} \to \text{Validator} \to \text{Repair}^{\le 2} \to \text{SafeFallback}$), the system guarantees **semantic richness** alongside **100% invariant compliance**.

### 5.6 Multimodal Video & Creative Grounding
When a request asks for creative edits or video hook improvements, the agent combines quantitative segment telemetry with visual VLM inspection:
- **Segment Drop-Off Rate**: $\text{DropOff}_j = \frac{\text{playbacks\_at\_start}_j - \text{playbacks\_at\_end}_j}{\text{playbacks\_at\_start}_j} \times 100\%$
- **Segment CTA Engagement**: $\text{CTA\_per\_100}_j = \frac{\text{cta\_clicks}_j}{\text{playbacks\_at\_start}_j} \times 100$
- **Visual Grounding**: OpenCV extracts evenly spaced keyframes from `.mp4` assets with exact timestamps (`MM:SS`), allowing the VLM to verify what product, UI, or scene appears in high-engagement windows before proposing an opening cut.

### 5.7 Worked Example: From Raw Counts to Validated Plan
Suppose a client has **$B = \$180$**, objective **`cost_per_outcome`**, and secondary limit **`seven_day_uninstall_rate <= 10%`**:
1. **Filter by `as_of`**: Any report with `reported_on > as_of` or `settles_on > as_of` is marked `pending` (`null`) and excluded from funding.
2. **Evaluate candidates**:
   - *Ad A (Video, Market 1)*: $\$72$ spend, $12$ orders $\rightarrow \text{CPA} = \$6.00$; uninstalls $3/25 = 12.0\%$ (**fails** $\le 10\%$).
   - *Ad B (Text, Market 1)*: $\$72$ spend, $8$ orders $\rightarrow \text{CPA} = \$9.00$; uninstalls $1/25 = 4.0\%$ (**passes** $\le 10\%$, Wilson 95% CI: $[0.71\%, 19.54\%]$); `ad_limit` cap $= \$55$.
   - *Ad A (Video, Market 2)*: $\$90$ spend, $15$ orders $\rightarrow \text{CPA} = \$6.00$; uninstalls $1/30 = 3.33\%$ (**passes** $\le 10\%$); `scope` cap $= \$110$.
3. **Allocate & Reconcile**: Fund Ad B in Market 1 (`$55`) and Ad A in Market 2 (`$110`), leaving `unallocated_budget_usd = $15` (`55 + 110 + 15 = 180`), and propose a follow-up test using the highest-CTA video segment timestamp.

---

## 6. End-to-End Agent Execution Flow

```mermaid
sequenceDiagram
    participant CLI as main.py (16 Workers)
    participant Agent as agent.py
    participant Tools as code/tools/
    participant LLM as LLM / VLM Provider
    participant Val as validator.py

    CLI->>Agent: run_case(case_id)
    Agent->>LLM: System Prompt + case_id
    LLM->>Tools: Turn 1 (Batched): get_request, list_eligible_scopes, compute_scope_metrics_summary, get_ab_tests, get_video_segments
    Tools-->>LLM: Cutoff-filtered JSON with source_ids
    LLM->>Tools: Turn 2: get_brief, get_creative, run_ab_analysis, inspect_media (VLM keyframes)
    Tools-->>LLM: Brief, copy, z-test/Fisher p-value, VLM visual observations
    LLM-->>Agent: Turn 3: Final JSON Plan
    Agent->>Val: validate_plan(case_id, plan)
    alt Validation Fails
        Val-->>Agent: Exact invariant errors
        Agent->>LLM: Repair Prompt (max 2 rounds)
        LLM-->>Agent: Corrected JSON Plan
    end
    Agent-->>CLI: Validated Plan + Full Trace (code/traces/<case_id>.json)
```

---

## 7. Repository Structure

```text
.
├── .gitignore                        # Excludes .env, caches, traces, generated CSVs/ZIPs
├── README.md                         # This documentation
├── AGENTS.md                         # Challenge rules and development transcript spec
├── problem_statement.md              # Full task specification
├── SUBMISSION.md                     # Packaging and upload instructions
├── dataset/                          # Read-only input CSVs, 8 SQLite DBs, briefs, media
└── code/
    ├── main.py                       # Concurrent CLI (--sample, --resume, --workers, --model)
    ├── agent.py                      # Tool-calling loop, 2-round repair, single-pass local mode
    ├── llm_client.py                 # Unified OpenAI/Gemini/OpenRouter/Ollama client + cache
    ├── requirements.txt              # Pinned Python dependencies
    ├── .env.example                  # Environment variable template (no secrets)
    ├── README.md                     # Solution-level quick-start inside code.zip
    ├── prompts/
    │   ├── system.md                 # Agent system instructions & JSON schema
    │   ├── repair.md                 # Deterministic error repair prompt
    │   └── judge.md                  # LLM-as-judge trace audit rubric
    ├── tools/
    │   ├── db.py                     # Read-only SQLite + as_of/settles_on helpers
    │   ├── retrieval_tools.py        # Request, brief, scopes, delivery, outcomes, secondary
    │   ├── ab_tools.py               # Arm pooling + two-proportion z-test & Fisher exact
    │   ├── creative_tools.py         # Copy, video segments, OpenCV keyframe VLM inspection
    │   └── validator.py              # 7-point deterministic validator + safe fallback
    ├── evaluator/
    │   └── main.py                   # Programmatic + trace + LLM-judge evaluator
    ├── evaluation/
    │   ├── evaluation.md             # Per-case verdicts & failure taxonomy (500 cases)
    │   └── usage_report.md           # Model calls, tokens, and cost breakdown
    └── docs/
        ├── data_notes.md             # Full SQLite schema profile & edge cases
        └── DECISIONS.md              # Architecture choices, trade-offs, AI vs. human review
```

---

## 8. Quick Start & Setup

### Prerequisites
- Python **3.9+**
- An API key for **OpenAI**, **Gemini**, **OpenRouter**, or a local **Ollama** instance.

### Installation

```bash
# 1. Clone the repository
git clone https://github.com/interviewstreet/hackerrank-orchestrate-december26.git
cd hackerrank-orchestrate-december26

# 2. Install pinned Python dependencies
pip install -r code/requirements.txt

# 3. Configure environment variables (never commit .env)
cp code/.env.example .env
# Edit .env and set OPENAI_API_KEY, GEMINI_API_KEY, OPENROUTER_API_KEY, or OLLAMA_BASE_URL
```

---

## 9. Running the Agent & Evaluator

### Run on the 37 Sample Requests
```bash
python code/main.py --sample --workers 8 --output sample_run_output.csv
python code/evaluator/main.py --sample --csv sample_run_output.csv
```

### Run on the 500 Scored Requests
```bash
# Full run with 16 concurrent workers and automatic resume
python code/main.py --workers 16 --resume --output output.csv
```

**Supported CLI Flags (`code/main.py`):**
- `--sample`: Run against `dataset/sample_marketing_requests.csv`.
- `--case-ids case_01,case_02`: Run specific `case_id`s only.
- `--limit N`: Run at most `N` cases (useful for timing/cost checks).
- `--resume`: Skip cases that already have a valid trace in `code/traces/`.
- `--model MODEL`: Override the model from `.env`.
- `--workers N`: Number of concurrent worker threads (default: `16`).
- `--fast-local`: Single-pass evidence-grounded mode for local CPU inference.
- `--fallback-remaining`: Fill any uncached cases with `build_safe_fallback_plan`.

### Run the Evaluator & Generate Reports
```bash
python code/evaluator/main.py --csv output.csv --judge --judge-limit 100
```
Outputs:
- `code/evaluation/evaluation.md`
- `code/evaluation/usage_report.md`

---

## 10. Evaluation Results & Telemetry

### Sample Validation (`37` Worked Cases)
- **`validate_plan` on `dataset/sample_output.csv`**: **37 / 37 (100.0%)**
- **Agent on `sample_marketing_requests.csv`**: **37 / 37 (100.0%)** evaluator pass rate, **23 / 37** exact allocation match, **0.824** mean pair Jaccard, **\$1.00** mean absolute unallocated difference.

### Full Scored Run (`500` Cases)
- **Execution mix**: `300 / 500` cases completed by LLM tool-calling agents (`gemini-3.1-flash-lite`, `gemini-3.5-flash-lite`, `gemini-3-flash-preview`, `gemini-3.6-flash`, `gemini-3.8-flash`, `openai/gpt-4o-mini`, `nvidia/nemotron-3.5-lightning:free`, `qwen2.5:1.5b`) and `200 / 500` completed via validated `build_safe_fallback_plan` after external free-tier/credit API quotas were exhausted.
- **CSV integrity**: **500 / 500** unique `case_id`s, exact header, 100% valid JSON columns, **0** budget mismatches, **0** eligibility violations, **0** secondary-limit breaches, and **0** temporal leakage errors.
- **Evaluator pass rate** ([`code/evaluation/evaluation.md`](code/evaluation/evaluation.md)): **330 / 500 (66.0%)** (remaining failures are primarily missing LLM-generated creative/A/B fields on the 200 fallback traces).
- **Token & cost summary** ([`code/evaluation/usage_report.md`](code/evaluation/usage_report.md)):
  - **Total model calls**: `1,236`
  - **Total tokens**: `6,309,406` (`5,817,610` input + `491,796` output; avg `12,618.8` / request)
  - **Estimated total cost**: `\$0.8044` (avg `\$0.001609` / request)

---

## 11. Packaging & Submission

All three required deliverables are verified at the repository root:
1. **`output.csv`** — 500 scored campaign plans generated by `code/main.py`.
2. **`code.zip`** — Staged from `code/` (excluding `.env`, `.cache/`, `__pycache__/`, `dataset/`) with `evaluation/evaluation.md` and `evaluation/usage_report.md` at the archive root.
3. **`chat_transcript.zip`** — Contains `log.txt` and `agent-trace.zip` (with all API keys redacted) at the archive root.

**Reproducibility Note:** All LLM calls use `temperature=0.0` and an on-disk prompt-hash cache (`code/.cache/llm/`), though minor provider-side nondeterminism can still occur on uncached runs.

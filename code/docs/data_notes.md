# Data Profile & Schema Notes

Generated from `dataset/` SQLite databases, CSVs, and `campaign_briefs/`.

## 1. Request & Output CSVs

- `dataset/marketing_requests.csv`: **500** scored rows.
- `dataset/sample_marketing_requests.csv`: **37** sample rows.
- `dataset/sample_output.csv`: **37** worked reference plans.
- Request columns:
  `case_id`, `campaign_id`, `question`, `as_of`, `decision_deadline`, `budget_usd`, `objective`, `success_event`, `outcome_value_usd`, `incentive_cost_usd`, `secondary_metric`, `secondary_operator`, `secondary_limit_pct`
- Objective distribution (500 scored requests):
  - `cost_per_outcome`: 418
  - `net_value`: 52
  - `max_confirmed_outcomes`: 30
- Secondary operator distribution:
  - `<=`: 490
  - `>=`: 10
- `budget_usd`: min 120.0, max 215.0 (note: `sample_marketing_requests.csv` also has `case_34` with `budget_usd=0`).

## 2. SQLite Schemas, Row Counts, and Join Keys

| Database | Table | Rows | Primary / Join Keys | Date / Cutoff Columns |
| --- | --- | ---: | --- | --- |
| `case_scopes.sqlite` | `case_scopes` | 1,239 | `scope_id` (PK), `case_id` | — |
| `ad_limits.sqlite` | `ad_limits` | 792 | `limit_id` (PK), `scope_id`, `ad_id` | `effective_on`, `reported_on` |
| `ads.sqlite` | `ads` | 221 | `ad_id` (PK), `campaign_id` | — |
| `delivery_report.sqlite` | `delivery_report` | 2,155 | `delivery_id` (PK), `scope_id`, `ad_id` | `delivery_date` |
| `outcome_reports.sqlite` | `outcome_reports` | 4,571 | `report_id` (PK), `delivery_id` | `reported_on`, `settles_on` |
| `secondary_reports.sqlite` | `secondary_reports` | 2,193 | `report_id` (PK), `delivery_id` | `reported_on`, `settles_on` |
| `ab_tests.sqlite` | `ab_tests` | 210 | `(comparison_id, arm_id, delivery_id)` | `reported_on` |
| `video_segment_metrics.sqlite` | `video_segment_metrics` | 594 | `segment_report_id` (PK), `delivery_id` | `reported_on` |

### Key Columns & Edge Cases Observed

1. **`case_scopes`**: `scope_id, case_id, country, region, audience, platform, channel, device, os, language, age_band, eligible, max_spend_usd`.
   - `eligible` can be `1` (726), `0` (468), or `NULL` (45). Only `eligible = 1` is bookable.
   - `max_spend_usd` can be `0` (29 rows with `eligible=1`—closed/exhausted) or `NULL` (80 rows with `eligible=1`).
2. **`ad_limits`**: `limit_id, scope_id, ad_id, max_spend_usd, remaining_capacity, effective_on, reported_on, reason`.
   - Tightens or overrides scope cap for a specific `(scope_id, ad_id)` when `reported_on <= as_of` and `effective_on <= as_of`. Can set `max_spend_usd = 0.0` (hard stop).
3. **`ads`**: `ad_id, campaign_id, ad_copy, cta, media_path, ad_source, brand`.
   - `ad_source`: `'campaign'` (207) or `'peer'` (14). Peer ads are context/benchmark only and **never funded**.
   - `media_path`: relative to `dataset/`, `.jpg`/`.png` or `.mp4`.
4. **`delivery_report`**: `delivery_id, scope_id, delivery_date, impressions, clicks, interactions, video_starts, spend_usd, ad_id`.
   - Multiple deliveries can exist for the same `(scope_id, ad_id)` (10 pairs); metrics must be aggregated from counts/spend, never averaged ratios.
5. **`outcome_reports`**: `report_id, delivery_id, event, stage, count, reported_on, settles_on, measurement_definition`.
   - `stage` is `'funnel'` (2,289) or `'outcome'` (2,282). Only `event == success_event` (usually `stage == 'outcome'`) counts as the qualifying outcome.
   - 62 rows have `count IS NULL` and `settles_on IS NOT NULL` (pending qualification review).
6. **`secondary_reports`**: `report_id, delivery_id, metric, numerator, denominator, window_days, reported_on, settles_on`.
   - 77 rows have `numerator IS NULL` and `settles_on IS NOT NULL` (pending review window).
   - Rate is `100.0 * numerator / denominator` (in percent).
7. **`ab_tests`**: `comparison_id, arm_id, delivery_id, assignment_method, changed_element, held_fixed, reported_on`.
   - 98 distinct `comparison_id`s; 14 arms span multiple `delivery_id`s (pool counts/spend when aggregating an arm).
8. **`video_segment_metrics`**: `segment_report_id, delivery_id, segment_start_ms, segment_end_ms, playbacks_at_start, playbacks_at_end, cta_clicks, reported_on`.
   - Timestamps are in milliseconds from video start (`00:03–00:04` = 3000–4000 ms).
9. **`campaign_briefs/`**: 30 markdown files, each containing `Campaign ID` (`campaign_01`..`campaign_30`).

## 3. Hypotheses from Sample Worked Plans (Validation Signals Only)

- **Effective cap per `(ad_id, scope_id)`**: `min(scope.max_spend_usd, ad_limit.max_spend_usd)` (if `ad_limit` exists by `as_of`), and `0` if `eligible != 1` or `ad_source != 'campaign'`.
- **Primary metric computation**:
  - `cost_per_outcome`: `spend_usd / qualifying_outcomes` (if `qualifying_outcomes > 0`, else `null` / `unavailable`).
  - `max_confirmed_outcomes`: `qualifying_outcomes` (integer count).
  - `net_value`: `qualifying_outcomes * (outcome_value_usd - incentive_cost_usd) - spend_usd` (observed in `case_12` and `case_27` where `outcome_value_usd` is 26.0 and 42.0).
- **Secondary limit**: Must be `confirmed` (`numerator is not None`, `reported_on <= as_of`, and `settles_on is None or settles_on <= as_of`) AND satisfy `value <= limit` (or `>= limit`) to receive funding. Pending or failing variants are not funded.
- **Unallocated budget**: `budget_usd - sum(allocation_usd)`. Remains unallocated when caps bind, no eligible variant passes the secondary limit, or `budget_usd == 0`.
- **Proposed tests**: Included when the request asks for a test or evidence is insufficient/confounded; includes `estimated_cost_usd`, `available_for_test_usd`, `fits_budget` when test prices are given in the request.

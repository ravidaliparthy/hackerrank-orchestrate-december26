# Token Usage and Cost Report

- **Scored requests**: 500
- **Traces analyzed**: 500
- **Total model calls**: 1236 (cache hits: 0, 0.0%)
- **Total retries**: 563
- **Total input tokens**: 5,817,610
- **Total output tokens**: 491,796
- **Total tokens**: 6,309,406 (avg 12,618.8 / request)
- **Estimated total cost (USD)**: \$0.8044 (avg \$0.001609 / request)
- **Average case latency**: 55352.6 ms

## Per-Model Breakdown

| Provider / Model | Calls | Cache Hits | Input Tokens | Output Tokens | Est. Cost (USD) |
| --- | ---: | ---: | ---: | ---: | ---: |
| gemini / gemini-3-flash-preview | 18 | 0 | 103,511 | 5,210 | \$0.0596 |
| gemini / gemini-3.1-flash-lite | 598 | 0 | 2,553,037 | 190,959 | \$0.3317 |
| gemini / gemini-3.5-flash-lite | 531 | 0 | 2,630,447 | 218,557 | \$0.3504 |
| gemini / gemini-3.6-flash | 15 | 0 | 92,445 | 4,535 | \$0.0166 |
| gemini / gemini-3.8-flash | 5 | 0 | 61,127 | 6,079 | \$0.0128 |
| ollama / qwen2.5:1.5b | 2 | 0 | 7,009 | 720 | \$0.0000 |
| openrouter / nvidia/nemotron-3.5-lightning:free | 23 | 0 | 203,724 | 51,789 | \$0.0000 |
| openrouter / openai/gpt-4o-mini | 44 | 0 | 166,310 | 13,947 | \$0.0333 |

## Per-Stage Breakdown

| Stage | Calls | Input Tokens | Output Tokens | Est. Cost (USD) |
| --- | ---: | ---: | ---: | ---: |
| agent | 1218 | 5,723,994 | 476,773 | \$0.7900 |
| agent_single_pass | 1 | 3,266 | 360 | \$0.0000 |
| repair_1 | 13 | 65,973 | 10,989 | \$0.0105 |
| repair_2 | 4 | 24,377 | 3,674 | \$0.0039 |

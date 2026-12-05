# Expanded Qwen pilot handoff

Hopper completed both jobs for the eight remaining pilot problems. We saved all 32 attempts. Nineteen produced frozen submissions for held-out grading, and 13 reached a configured agent limit. The 11 completed agent attempts passed all their visible cases. The evidence records no visible test edits.

| Benchmark | Standard submissions | Agent submissions | Agent timeouts | Hopper job |
| --- | ---: | ---: | ---: | --- |
| APPS | 4 | 8 | 4 | `4277184` |
| LiveCodeBench | 4 | 3 | 9 | `4277187` |

| Problem | Standard | A | B | C |
| --- | --- | --- | --- | --- |
| `apps-33` | Submitted | Timeout | Timeout | Timeout |
| `apps-1136` | Submitted | 8/8 | 8/8 | 8/8 |
| `apps-1227` | Submitted | 6/6 | 6/6 | Timeout |
| `apps-1326` | Submitted | 6/6 | 6/6 | 6/6 |
| `lcb-abc378_e` | Submitted | Timeout | Timeout | Timeout |
| `lcb-abc379_e` | Submitted | Timeout | Timeout | Timeout |
| `lcb-abc384_f` | Submitted | 3/3 | 3/3 | Timeout |
| `lcb-abc389_e` | Submitted | Timeout | Timeout | 2/2 |

**For Tisha.** Grade the 19 frozen submissions using each request's `split_id`. Save the result as `audit.json` beside the submission. The 13 timeout folders have no scorable submission. Some evidence records show interim scores from visible-test tool calls.

**For Mann.** Merge `batches/` and `runs/` into a working copy of the three earlier Qwen handoffs to show all 40 attempts. Use the status and final visible outcome in `result.json`. Interim visible scores stay in the evidence view. [Standard baselines](../first-standard/) · [APPS agent runs](../first-agent-apps49/) · [LiveCodeBench agent runs](../first-agent-livecodebench/)

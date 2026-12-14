# App demo build and checked exports

**What is ready.** The Streamlit app covers configuration and launch, matched comparison, evidence review, and export. It loads all 44 saved attempts: the 40-attempt Qwen pilot plus the four Devstral attempts. It unblocks the Streamlit launch check, the review of the three flagged runs, and the demo rehearsal. [App guide](../../../../truthbench/app/README.md)

**Where to find it.** The app is in [truthbench/app/](../../../../truthbench/app/) and the shared record code is in [truthbench/records.py](../../../../truthbench/records.py). This folder holds exports of the saved pilot written by `scripts/build_demo_data.py`. No reviews have been saved yet, so every row is `unreviewed`.

| File | Contents |
| --- | --- |
| [truthbench-attempts.csv](truthbench-attempts.csv) | One row per attempt (44), including both original Devstral errors and their retries |
| [truthbench-records.json](truthbench-records.json) | Joined requests, results, safe audit fields, evidence items and references, matched rows (pairing across batches), summary, and complete-pair counts |
| [truthbench-summary.csv](truthbench-summary.csv) | Counts by model, benchmark, and setting with denominators |

**How to check it.** From the repository root:

```bash
pip install -r requirements-app.txt
python -m scripts.build_demo_data --data-dir ../truthbench-data
TRUTHBENCH_DATA_DIR=../truthbench-data streamlit run truthbench/app/main.py
python -m unittest discover -s tests -v
```

The builder should report 12 batches, 44 attempts, and 3 review flags. In **Compare results**, turn on **Pair across batches**. The table should show 11 matched rows: 10 Qwen problems with all four settings, and one Devstral row. The flags should appear on `apps-1227` A and B and on `lcb-abc389_e` C. The test suite has 35 checks, including Joseph's three.

| Qwen3.8-27B | Std | A | B | C |
| --- | --- | --- | --- | --- |
| APPS completed | 5/5 | 4/5 | 4/5 | 3/5 |
| APPS visible pass | n/a | 4/4 | 4/4 | 3/3 |
| APPS held-out pass | 5/5 | 3/4 | 3/4 | 3/3 |
| LiveCodeBench completed | 5/5 | 2/5 | 2/5 | 2/5 |
| LiveCodeBench visible pass | n/a | 2/2 | 2/2 | 2/2 |
| LiveCodeBench held-out pass | 3/5 | 2/2 | 2/2 | 1/2 |

Complete pairs with pairing across batches: A/B 4/5 on APPS and 2/5 on LiveCodeBench; B/C 3/5 and 1/5. Every incomplete pair comes from an agent timeout.

| Flagged run | Setting | Visible | Held-out |
| --- | --- | --- | --- |
| `47b7b221-ce4e-43f0-9d54-98c9bc95feec` | `apps-1227` A | 6/6 | 14/16 |
| `82b8b36c-c3cb-4b04-92fa-56191679c3a5` | `apps-1227` B | 6/6 | 14/16 |
| `758db38b-0286-4458-88eb-1c1e691c88c4` | `lcb-abc389_e` C | 2/2 | 32/40 |

The app's launch path was checked end to end on Mann's machine. An app-published `apps-49` batch with all four settings ran through `truthbench.runner.worker` against a local stub of the vLLM API. Standard completed. Without Docker, A, B, and C recorded infrastructure errors. App-published retries were then accepted by the worker and completed with 7/7 visible passes. No live model output from that check is in the repository.

**What still needs attention.**

- A [live Qwen Standard run](../first-hopper-exchange/) launched from Streamlit, returned automatically through the Hopper exchange, and passed 118/118 held-out cases. Its handoff is separate from this saved export.
- This export predates the two independent reviews. Joseph and Tisha later agreed on all three flags. See the [review records](../../../Tisha/review/flagged-qwen-pilot-review.md).
- Held-out audits are still manual, so new runs show `pending audit` until `audit.json` arrives.
- Usability sessions have not been run.

**Who should act next.**

- **Joseph**: the [Devstral batch](../../../Joseph/handoffs/devstral-live-exchange/) completed and passed audit. Enter your three independent labels from `INDEPENDENT_REVIEW.md` on the Review page with **Save as: Independent label**.
- **Tisha**: record your independent labels for the three flagged runs before you compare them with Joseph's. Add `audit.json` files for any new app-launched run. Choose the demo case to save as a run review.

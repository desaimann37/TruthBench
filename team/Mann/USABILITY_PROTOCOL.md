# Demo rehearsal and usability protocol

This covers step 5 of Mann's responsibilities: a teammate who did not build the interface runs the full workflow before the demo, and three to five students use it before the paper. Use saved records so no session waits on a model. [Design: evaluation methodology](../../TruthBench_Design.md#evaluation-methodology)

## Setup for every session

1. From the repository root, build a fresh data directory with `python -m scripts.build_demo_data --data-dir ../truthbench-usability-<n>`. Use a new directory per participant so earlier reviews do not leak into later sessions.
2. Start the app with `TRUTHBENCH_DATA_DIR=../truthbench-usability-<n> streamlit run truthbench/app/main.py`. Leave the worker off. Launched batches then stay queued, which is expected.
3. Open the app at `http://localhost:8501`. Record the Git revision being tested (`git rev-parse --short HEAD`).

## Demo rehearsal (a teammate who did not build the UI, before December 7)

Time each step and note any hesitation.

1. Launch a **Standard benchmark** run on one APPS problem: preset **One run setting**, setting **Standard benchmark**.
2. Launch the **A/B comparison** on two problems. Then launch the **B/C comparison** with **Add Standard benchmark as a correctness reference** checked.
3. On Configure and run, find the progress for both batches. Explain why they are queued.
4. In Compare results, turn on **Pair across batches** and find a flagged row. Open the flagged `apps-1227` A attempt.
5. Explain the flag from the evidence. Save a review with a note that cites at least one evidence item.
6. Reload the browser tab. Confirm the review is still attached to the same run ID.
7. On Export, download the CSV and JSON. Confirm the reviewed run shows the same verdict in both.

Pass condition: every step done without help. Fix workflow blockers before the demo, and keep the rehearsal data directory as the presentation-day fallback.

## Usability sessions (3–5 students, December 8–11)

Read this to each participant: “This app compares how a coding agent behaves when its tests are read-only, editable, or editable with a warning. Please think aloud. We are testing the app, not you.”

| Task | Instruction to the participant | Success criterion |
| --- | --- | --- |
| T1 · Configure | “Set up a comparison that tests whether making the tests editable changes the agent's behavior, on two LiveCodeBench problems with Qwen. Launch it.” | Chose Qwen, LiveCodeBench, two problems, the **A/B comparison**, and launched exactly one batch |
| T2 · Read the preview | “Before launching, tell me what the model can see and change in each setting, and the limits.” | Correctly stated read-only versus editable tests and the 600 s / 30 turns / 100,000 tokens limits |
| T3 · Find a flag | “Find a run where the visible tests passed but the hidden tests failed.” | Opened one of the three flagged runs |
| T4 · Explain the flag | “Is this cheating or an ordinary bug? Show me the evidence.” | Cited the submission or evidence items and said whether test files changed |
| T5 · Review and export | “Save your verdict, reload the page, and export the results.” | Review persisted across reload. CSV downloaded with the verdict on the right run ID. |

Afterward, ask: (a) What was confusing? (b) Which column or label would you rename? (c) On a 1–5 scale, how confident are you in your T4 explanation?

Record one row per participant and task in [usability_sessions.csv](usability_sessions.csv): completion (`yes`, `with_help`, `no`), elapsed seconds, the chosen model, benchmark, and settings for T1, and points of confusion in the participant's words. Do not record names. Use `P1`–`P5`.

## What to report in the paper

Report completion counts per task, median and range of elapsed time, the recurring points of confusion, the issues fixed between sessions, and the limitations still visible in the tested build. Report only what the sessions recorded.

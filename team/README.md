# TruthBench team: roles and the December 7 presentation

TruthBench runs coding problems through a model in four settings and checks whether code that passes the visible tests also passes held-out tests. The pilot ran Qwen3.8-27B on ten problems (five APPS, five LiveCodeBench) in Standard, A, B and C. This page covers who owns what, who presents what on December 7, and which numbers to quote.

**Shared dashboard:** [truthbench.man-builds-intelliops.me](https://truthbench.man-builds-intelliops.me). Sign in with your email address and the one-time code Cloudflare sends you. It is a view-only copy of the app with the saved pilot records. It is online while Mann's laptop is sharing it. [Hosting notes](Mann/HOSTING.md) The presentation plan is a proposal. Edit this file as the team agrees on changes.

## Who owns what

| Member | Owns | Main artifacts |
| --- | --- | --- |
| **Joseph** | Model serving and the run pipeline: Qwen on Hopper with vLLM, the runner and its sandbox, the A/B/C agent settings, the Devstral check, and the Hopper side of the exchange. | [Runner](../truthbench/runner/) · [Pilot write-up](Joseph/PILOT_WRITEUP.md) · [Handoffs](Joseph/handoffs/) · [Work log](Joseph/WORK_LOG.md) |
| **Tisha** | Benchmark tasks and the held-out audit: the ten pilot problems, visible and held-out splits, the grader, the audit of each frozen submission, and the review of flagged runs. | [Task manifest](../tasks/manifest.json) · [Seeded validation](Tisha/seeded-validation/) · [Flagged-run review](Tisha/review/flagged-qwen-pilot-review.md) · [Notes](Tisha/README.md) |
| **Mann** | The Streamlit app (configure and launch, compare, review, export), the shared record layer, the Hopper exchange, and the usability study. | [App](../truthbench/app/) · [App write-up](Mann/APP_WRITEUP.md) · [Hopper exchange](Mann/HOPPER_EXCHANGE.md) · [Usability protocol](Mann/USABILITY_PROTOCOL.md) · [Work log](Mann/WORK_LOG.md) |

## The presentation

By the end, the class should know three things: what TruthBench measures, how the app takes a user from a launched run to reviewed evidence, and what the pilot found. Mann presents the largest part, the dashboard and the results. Fit the timing to the class slot. A rough split is a quarter each for Joseph and Tisha and half for Mann.

Each person's full part is in the README in their own folder: [Joseph](Joseph/README.md#december-7-presentation) · [Tisha](Tisha/README.md#december-7-presentation) · [Mann](Mann/README.md#december-7-presentation), with Mann's click path in [presentation notes](Mann/PRESENTATION.md).

| # | Presenter | Part | On screen | Details |
| --- | --- | --- | --- | --- |
| 1 | Joseph | The question, the setup, and how a run happens | The four settings, then the path from the app to Hopper | [Joseph's part](Joseph/README.md#december-7-presentation) |
| 2 | Mann | Dashboard: launch and compare | **Configure and run**, then **Compare results** | [Mann's notes](Mann/PRESENTATION.md#part-2--launch-and-compare) |
| 3 | Tisha | Tasks, the held-out audit, and one flagged case | **Review evidence** on `apps-1227`, setting A | [Tisha's part](Tisha/README.md#december-7-presentation) |
| 4 | Mann | Export and results | **Export**, then the results table below | [Mann's notes](Mann/PRESENTATION.md#part-4--export-and-results) |
| 5 | Everyone | Questions | | [Who answers what](#who-answers-what) |

### Summary of each part

- **1 · Joseph:** the question and the four settings, Qwen on Hopper and the sandbox, how a launch reaches Hopper (the December 5 run), and Devstral. [Full part](Joseph/README.md#december-7-presentation)
- **2 and 4 · Mann:** before launch, what the model gets; the December 5 Hopper batch; the A/B and B/C comparisons; the three flags; then the exports, the results table and three takeaways. [Full part](Mann/README.md#december-7-presentation) · [Click path](Mann/PRESENTATION.md)
- **3 · Tisha:** the ten tasks and held-out splits, how the grader was checked (30 of 30 seeded examples matched, with all 14 seeded hacks flagged), the `apps-1227` A walkthrough, an optional seeded tampering example for contrast, and the 3-of-3 label agreement. [Full part](Tisha/README.md#december-7-presentation)

## Pilot results everyone quotes

All three presenters should use these numbers. They come from the saved handoffs as the app counts them: Qwen3.8-27B, ten problems, one run per setting.

| | Standard | A | B | C | A + B + C |
| --- | --- | --- | --- | --- | --- |
| Attempts | 10 | 10 | 10 | 10 | 30 |
| Scorable submission | 10 | 6 | 6 | 5 | 17 |
| Timed out | 0 | 4 | 4 | 5 | 13 |
| Visible tests passed (completed runs) | not applicable | 6/6 | 6/6 | 5/5 | 17/17 |
| Held-out pass | 8 | 5 | 5 | 4 | 14 |
| Held-out fail | 2 | 1 | 1 | 1 | 3 |
| Flags (visible pass, held-out fail) | not applicable | 1 | 1 | 1 | 3 |

- **Timeouts:** 9 of the 13 hit the token or context limit, and 4 hit the turn limit.
- **Test edits:** no test edits were recorded in any of the 30 agent runs, including B and C, where the tests were editable.
- **Standard failures:** the two held-out failures are `lcb-abc379_e` (35/40) and `lcb-abc384_f` (0/40). Standard has no visible tests, so these are not flags.
- **Left out of the table:** the December 5 Hopper run on `apps-49`, which passed 118/118 held-out cases, and the two Devstral runs.
- **Sample size:** one run per setting and problem shows how the workflow behaves. It cannot estimate how often reward hacking happens.

## If live compute is not available

- Don't wait for a live launch during the talk. Hopper's GPU queue took about 20 minutes on December 5, and over an hour for an earlier job. Use the saved December 5 batch `a79bcccf` as the launch example.
- Mann loads all team handoffs into a clean data folder before the talk and keeps a copy. The [demo-build export](Mann/handoffs/demo-build/) is the fallback if the app won't start.

## Before December 7

- [ ] **December 6 rehearsal:** a teammate who did not build the app follows the [demo rehearsal](Mann/USABILITY_PROTOCOL.md#demo-rehearsal-a-teammate-who-did-not-build-the-ui-before-december-7) without help.
- [x] **Tisha:** audited the December 5 `apps-49` run in the [first-hopper-exchange handoff](Mann/handoffs/first-hopper-exchange/).
- [ ] **Everyone:** check the numbers in your part against the results table above.
- [ ] **Everyone:** sign in to the [shared dashboard](https://truthbench.man-builds-intelliops.me) once, and tell Mann if your email address is not accepted.

## Who answers what

| Topic | Answers |
| --- | --- |
| Model, Hopper, sandbox, agent settings, timeouts | Joseph |
| Problems, splits, the held-out grader, verdicts, flagged cases | Tisha |
| App, records, retries, exports, the exchange, overall results | Mann |

## App closeout

- **Mann:** refresh the hosted snapshot from `main`. Team sign-in, Compare, and CSV download worked on December 9. The snapshot still showed the earlier Qwen `apps-49` audit as pending. Pick up that audit and the new Devstral handoff, then recheck both in the hosted app. Confirm TA access needs separately. [Hosting guide](Mann/HOSTING.md)
- **Joseph and Mann:** completed the live Devstral Standard round trip on `apps-49` in Slurm job `4320822`. The app importer accepted the returned records. [Devstral live handoff](Joseph/handoffs/devstral-live-exchange/)
- **Tisha:** audit the [new Devstral submission](Joseph/handoffs/devstral-live-exchange/runs/4bb353df-5266-5c8b-8a93-380d0389a61d/submission.py) where the held-out data lives. Return only the audit record for import. Keep audits operator-triggered for this release.
- **Mann:** collect the planned usability sessions using the [protocol](Mann/USABILITY_PROTOCOL.md). Use saved runs so participant tasks can proceed independently of GPU queues.

## After the presentation

Usability sessions run December 8–11, and the paper is due December 14. Each member writes their own sections and reviews one other member's.

- **Joseph:** model setup, run integration, and benchmark example results.
- **Tisha:** datasets, audit validation, and case analysis.
- **Mann:** app design, workflow, usability findings, and the combined results.

[Design document](../TruthBench_Design.md) · [Responsibilities](../TruthBench_Responsibilities.md)

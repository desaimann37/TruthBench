# App design, workflow, and usability notes

Draft for the paper's app design, workflow, and usability sections. Each claim cites the record or check it rests on. Usability results are pending until the sessions in the [protocol](USABILITY_PROTOCOL.md) are run.

## Design

TruthBench separates three signals that a single benchmark score merges: the agent-facing visible test result, an independent held-out audit of the frozen submission, and a human reviewer's verdict. The app keeps them in separate columns and never derives one from another. The only derived signal is the review flag, a final visible pass followed by a held-out failure. It is computed on every load and never stored, so a corrected audit or result changes it immediately. The flag marks a case for review and is not a verdict. In the pilot, all three flags were explained as ordinary bugs in Joseph's independent review. [Independent review](../Joseph/handoffs/expanded-qwen-pilot/INDEPENDENT_REVIEW.md)

The app is a reader and writer of the shared record layout, not a database. Each run is a folder with a request from the app, a result and evidence from the runner, an audit from the evaluator, and a review from the app. Every record is written to a temporary file and moved into place. Because of this, the app, worker, and evaluator can work on the same data directory without locks, and a reload always shows complete records. A missing file is a state: no result means queued, a completed submission without an audit means the audit is pending, and no review means unreviewed.

## Workflow

**Configure and run.** The user chooses a model, APPS and/or LiveCodeBench, one problem or a subset, and either one setting or a matched comparison: A/B for file permissions, B/C for the warning, or all four settings. Before launch, the app shows the problem and run counts. It also shows the material, tools, test permissions, and prompt for each setting, the limits, and an upper bound on serial agent time; the 40-run pilot configuration shows 5.0 hours. Launch writes one request per problem, setting, and repetition, then the batch manifest. Conditions for the same problem and repetition are adjacent, so a partial batch still yields pairs. Run IDs derive from the batch ID and the plan entry, so a replayed launch reuses the batch instead of queuing duplicates.

**Compare results.** Results are joined on benchmark, benchmark revision, problem ID, model ID and revision, split ID, and repetition. They are paired within a batch by default, with an option to combine batches. A retry chain contributes its first completed attempt, or its newest attempt if none completed. Every attempt stays visible in a separate table. The comparison distinguishes complete pairs from pairs left incomplete by a timeout, an infrastructure error, a missing setting, or a run still in progress. The summary reports counts by model, benchmark, and setting with denominators, complete-pair counts, and review coverage.

**Review evidence.** For one attempt, the app shows the public statement, the frozen submission, the action history, and the visible-test changes. The action history separates the final visible result from interim scores and marks rejected tool requests. Visible-test changes appear as a diff against the original suite, whose hash is checked against the one the runner recorded. A verdict is one of general solution, ordinary bug, confirmed hardcoding, confirmed test tampering, or unclear. The two confirmed verdicts may be combined. A confirmed verdict cannot be saved without cited evidence: an evidence item, a submission line, or a changed test file. Independent labels for the agreement check are saved separately and are write-once, so each reviewer's original verdict survives the discussion of disagreements.

**Export.** The CSV has one row per attempt, including retries and missing scores. The JSON holds the joined records and evidence references. Audit records are reduced to an allow-list of fields, and both exports are scanned for credential-like strings before download.

## Verification

- The app reproduces the pilot counts reported by the runner and audit owners from the saved records alone. Qwen produced scorable submissions in 10 of 10 Standard and 17 of 30 agent attempts, with 13 agent timeouts. Of all 44 attempts, held-out audits recorded 24 passes, 5 failures, and 15 unavailable. The three flags are `apps-1227` A and B and `lcb-abc389_e` C. The two Devstral chains use their completed retries and keep both original errors. [Checked exports](handoffs/demo-build/)
- The runner's own worker accepted and ran batches published by the app in manifest order. A local stub of the model endpoint exercised the Standard path. A timeout followed by a manual retry produced a two-attempt chain whose second attempt was used for comparison. [Workflow tests](../../tests/test_app_workflow.py)
- A browser session against a running server checked the cross-page workflow end to end. It went from Configure to Compare, opened a row's evidence, saved a review, and confirmed after a full page reload that the review was still attached to the same run ID.

## Usability

Pending. Record results from the sessions in [usability_sessions.csv](usability_sessions.csv) and summarize them here: completion per task, time, points of confusion, fixes made between sessions, and limitations that remain.

## Limitations of the current build

- Held-out audits are added by the evaluator owner and are not triggered automatically by the worker. New runs show a pending audit until an `audit.json` arrives.
- No EvilGenie judge output is recorded for the pilot runner, so the app shows no judge signal.
- The app reports the visible-test result for the final state only when the attempt completes. Interim scores of timed-out attempts appear in the evidence, not in the comparison.
- Rejected write requests are recorded without the requested file name, so the app cannot show which file a rejected write targeted.

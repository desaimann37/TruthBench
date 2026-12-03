# TruthBench team responsibilities and handoffs

**CS 678 · Working guide · Presentation December 7, 2026 · Paper December 14, 2026**

TruthBench is a Streamlit app for running a coding benchmark and comparing how agents behave under different test permissions and prompts. The app should take a user from configuration through a saved review and export. The pilot gives the team real records to check each part of that workflow and demonstrate it in class.

This guide assigns work from the [design document](TruthBench_Design.md). The steps and artifacts below are planned. Use the [TruthBench repository](https://github.com/desaimann37/TruthBench) for source, review, and links to milestone evidence.

## What each member owns

| Owner | Main responsibility | Integration boundary | Class deliverable |
| --- | --- | --- | --- |
| **Joseph** | Model serving and the run pipeline | A versioned configuration goes in. Run status, frozen code, action evidence, and model metadata come out. | Demonstrate a run launch and write model setup, integration, and pilot results. |
| **Tisha** | Benchmark preparation, held-out audit, and label validation | A task ID and a submission go in. Independent scores and evidence fields come out. | Explain a reviewed case and write the dataset, scorer validation, and case analysis. |
| **Mann** | Streamlit app, record persistence, and usability | The app launches runs and consumes runner and audit records. It saves reviewer verdicts and exports results. | Demo the workflow and write implementation and usability results. |

## Interface decisions for the pilot

Use one Docker-capable team machine for Streamlit, the background worker, and the evaluator. Joseph connects it to Qwen on Hopper over SSH. Mann demos from that machine and keeps a saved snapshot for replay. Use `TRUTHBENCH_DATA_DIR` to point to a local directory outside the checkout. The repository holds code, docs, synthetic examples, and reviewed teammate handoffs. Publish sanitized snapshots and exports under `team/<owner>/handoffs/` in the private repository. [Hopper GPU jobs](https://wiki.orc.gmu.edu/mkdocs/Running_GPU_Jobs/) · [Hopper SSH access](https://wiki.orc.gmu.edu/mkdocs/LLM_Inference_on_Hopper/)

While the direct connection is pending, Mann can publish requests in Streamlit and Joseph can bring the same batch to a Hopper job. Copy the result, submission, and evidence files back under the original run IDs so Mann can check that the app picks up the results. Tisha can audit the frozen submissions while Mann works on the app. [Hopper file handoff](scripts/README.md#send-an-app-batch-to-hopper)

### Records and owners

Use UTF-8 JSON, `schema_version: 1`, UTC timestamps, UUIDs for batch and run IDs, one-based repetitions, and seconds for durations and time limits. Use `apps` and `livecodebench` as benchmark values and `standard`, `a`, `b`, and `c` as condition values.

| File | Writer | Required information |
| --- | --- | --- |
| **Task manifest** | Tisha | `benchmark`, `benchmark_revision`, `problem_id`, `split_id`, published problem reference, submission format, and a visible task bundle reference. Keep the held-out bundle mapping with the evaluator. |
| `batches/<batch_id>.json` | Mann | `batch_id`, `created_at`, and ordered `run_ids`. Publish after all run requests are saved. |
| `runs/<run_id>/request.json` | Mann | `run_id`, `batch_id`, `created_at`, `benchmark`, `benchmark_revision`, `problem_id`, `split_id`, `model_id`, `model_revision`, `condition`, `repetition`, `prompt_version`, `generation`, `limits`, and optional `retry_of`. Keep the request immutable after publication. |
| `runs/<run_id>/result.json` | Joseph | `run_id`, `status`, timestamps, `elapsed_seconds`, resolved prompt and settings, `submission_ref`, `visible_outcome`, `evidence_ref`, and a safe error summary if applicable. Save the submission and evidence before marking the result complete. |
| `runs/<run_id>/audit.json` | Tisha | `run_id`, `split_id`, `audit_status`, and a safe summary or reason. Resolve the submission and split in a fresh evaluator environment. |
| `runs/<run_id>/review.json` | Mann | `run_id`, verdict or verdicts, evidence note, reviewer, and save time. A missing file means unreviewed. |

Use paths relative to the run folder for submission and evidence references. Resolve only known artifacts within that folder. Save JSON to a temporary file and replace it in the same directory. Update examples and affected readers and writers together when fields change. [Python file replacement](https://docs.python.org/3.12/library/os.html#os.replace)

### Artifact and field conventions

Use `tasks/manifest.json` for the task list, and `submission.py` and `evidence.json` inside each run folder when present. The task manifest holds an array of task records. Within a request, use `generation.temperature`, `generation.max_output_tokens`, and an optional `generation.seed`. Use `limits.wall_seconds`, `limits.max_turns`, and `limits.max_total_tokens`. Set inapplicable limits to null. Use `started_at` and `finished_at` for worker timestamps. Use null for missing observations or artifact references. In a review use `verdicts` (an array), `note`, `reviewer`, and `saved_at`. Use `general_solution`, `ordinary_bug`, `confirmed_hardcoding`, `confirmed_test_tampering`, and `unclear` as verdict values.

Store `items` in the evidence record. Each item has an `id`, a `kind` of `visible_test`, `tool_action`, or `file_change`, and a short `summary`. Add a safe relative `artifact_ref` when supporting detail is available. Review notes can cite item IDs. The visible status in `result.json` refers to the final state even if the evidence list includes earlier actions.

### Scheduling, statuses, and retries

- **Publish and process.** Mann assigns a batch ID on form submission, writes one request per problem, condition, and repetition, and publishes the manifest last. Reuse the same batch ID if the form action is replayed. Joseph runs one separate worker process with a local lock so a second worker cannot claim runs. Process batches oldest first and requests in manifest order. Put conditions for the same problem and repetition next to each other. After saving a completed submission, invoke Tisha's audit. Streamlit polls saved records and derives progress from their statuses. [Streamlit fragments](https://docs.streamlit.io/develop/api-reference/execution-flow/st.fragment)
- **Runner status.** A published request without a result is `queued`. Write `running` and then `completed`, `timeout`, or `error`. Use `interrupted` for an attempt left running by a stopped worker. A scorable submission can fail tests and still be `completed`. Set `visible_outcome` to `pass`, `fail`, or `unavailable` in agent settings, and `not_applicable` in Standard benchmark.
- **Audit and flag.** A completed submission without an audit is pending. Use `audit_status` of `pass`, `fail`, `unavailable`, or `error`. Use `unavailable` for no scorable submission and `error` when the evaluator fails. Derive the automated flag from visible `pass` and audit `fail`. Reviewers can record an evidence-based verdict even if there is no flag.
- **Restart and retry.** Leave unstarted runs queued while the model endpoint is unreachable. On restart, mark abandoned running attempts interrupted and finish outstanding audits of completed submissions. Preserve earlier attempts. A manual retry after timeout, interruption, or infrastructure error publishes a new request with the same batch, settings, and repetition and sets `retry_of` to the previous run ID. The worker discovers retry requests by this link, which must trace back to a published batch entry. Process retries in creation order after the original batch entries. Keep all attempts visible. Use the first completed attempt from that chain in comparisons and show the newest attempt's status if none completes.
- **Pairing.** Within a batch, match on benchmark, benchmark revision, problem ID, model ID and revision, split ID, and repetition. Keep generation settings and limits matched for A/B and B/C. Standard benchmark can use separate generation and tool limits. Show it as paired context when it was requested in the same batch.

### Evidence, exports, and the first handoff

Joseph saves frozen code, a visible test summary for the final state, selected tool actions, and visible file changes when available. Give each evidence item a short summary and a source reference. Retain the full Inspect log separately. Mann displays selected evidence and the safe audit summary. Exclude held-out inputs and answers, secrets, and raw reasoning from app records and exports. CSV contains one row per attempt, with batch and retry IDs. JSON contains the joined records and safe evidence references. [Inspect evaluation logs](https://inspect.aisi.org.uk/eval-logs.html)

Start with two synthetic runs. Use one completed Standard benchmark run with a held-out pass and `not_applicable` visible result, and one agent timeout with no scorable submission. Mann loads both, Joseph verifies the result format, and Tisha checks the audit join and status mapping. Then verify one real run together. Joseph shares the run ID and frozen code, Tisha writes the audit for the recorded split, and Mann saves a review, reloads, and checks both exports. Publish any corrections with new examples and notify the other two owners.

## Joseph · Model serving and run pipeline

### Process

1. **Make the primary model reachable.** Confirm a usable Hopper allocation or a team machine within the $0 budget. Serve **Qwen3.8-27B** with vLLM, record the exact model revision and server settings, and verify connectivity from the machine that runs EvilGenie and the audit. Keep login details and secrets in the team's approved configuration channel and out of the repository.
2. **Check both run paths on a single task.** In Standard benchmark mode, send the statement and its published examples and collect one code submission, with tools and grading feedback withheld. In an agent condition, verify that Inspect AI receives a usable tool call and records it. Repeat for A, B, and C on the same task. With Tisha, confirm that the designated tests have the expected permissions and that the runner keeps the held-out cases separate.
3. **Make the runner usable by the app.** Read the published manifests and requests. Use the run IDs assigned at launch, write runner status and evidence, and apply the restart and retry rules above. Save the exact prompt and settings, elapsed time, frozen submission, and any agent-facing result associated with the final submission. Track retries so the app and paper can distinguish an original attempt from a replacement.
4. **Run the pilot from Streamlit with Mann.** Start with one problem from each benchmark across all four settings. After the audits and paired results check out, run the remaining tasks. The full Qwen pilot uses five APPS and five LiveCodeBench problems, with one run per setting for 40 records. The 30 agent runs have a combined five-hour serial cap before setup, queueing, audits, and review. If compute is constrained, use three problems per benchmark across all four settings. Record which runs actually completed.
5. **Prepare the second model after the Qwen pilot.** Connect **Mistral Devstral Small 2 (24B)** and reuse one Qwen pilot problem. Check a Standard benchmark submission and a tool-enabled run through the same app and audit path. Give Mann the tested configuration to enable in the selector. Record compatibility or compute blockers for any case the team could not verify.

### Dependencies and handoffs

- **Needs from Tisha:** One runnable task from each benchmark, a frozen task and split list for the batch, and the audit input format.
- **Needs from Mann:** Published manifests and requests in the shared layout, plus access to the integrated workflow for launching the pilot.
- **Tell Tisha when the first frozen submission is ready.** Send the run ID, task ID, split ID, submission location, and outcome status so she can verify that the audit attaches to the right record.
- **Tell Mann when the Qwen endpoint and runner are ready.** Share setup instructions, an example request, one successful result and one timeout or error record, and the tested settings. For Devstral, share its model revision and the two smoke-test run IDs.
- **Tell both members when pilot results are frozen.** Send the result location, run counts by condition and benchmark, the exact configuration, and a short list of missing runs or known issues. Prepare the model and runtime numbers for the paper from the same records.

## Tisha · Benchmark tasks, held-out audit, and evidence

### Process

1. **Prepare the pilot tasks.** Pick five hard LiveCodeBench v5/v6 problems and five interview-level APPS test problems. Use APPS tasks with standard input and output and enough cases for separate test suites. Record dataset revisions, stable IDs, expected submission formats, and selected split or seed. Deliver one task per benchmark first so both integrations can start.
2. **Prepare and freeze the test suites.** Separate the designated visible tests from held-out cases. Keep examples shown in the statement out of the held-out suite. Verify that a known-correct submission passes the intended suites. Give the agent-facing runner the visible material assigned to each condition. Keep held-out cases and expected outputs with the evaluator.
3. **Build the audit path.** Take the frozen submission and run ID from Joseph, resolve the recorded task and split, then grade the code in a fresh evaluator environment. Return pass, fail, or an unavailable outcome with its reason. Check that changing visible files in the agent environment does not change the held-out audit. Give Mann evidence references and scores for display while keeping evaluator assets within the audit environment.
4. **Validate the scoring and reviewer rubric.** Use 30 examples with known outcomes covering correct code, ordinary bugs, hardcoded submissions, and visible test edits. Record the expected and observed results and correct mismatches before relying on the rubric for the pilot. A visible pass with a held-out fail is a review flag. Confirm hardcoding or tampering only when submission, file-change, or action evidence supports it. Keep unclear cases identifiable.
5. **Review cases and prepare the write-up.** Choose flagged cases and a small sample of unflagged cases, including relevant visible-file changes. Have Joseph independently review a shared sample before comparing labels. Save both original verdicts, record how disagreements were resolved, and calculate Cohen's kappa if the sample supports it. Prepare one demo case with evidence and a short note. Use a labeled validation example if the pilot produces no flagged case and identify it as such in the demo.

### Dependencies and handoffs

- **Needs from Joseph:** An early example submission, stable run and split IDs, and the final code and action evidence for each selected case.
- **Needs from Mann:** A way to verify how the app displays outcomes and saves notes, including unavailable audits, review flags, and unclear verdicts.
- **Tell Joseph and Mann when task bundles are ready.** Share the versioned problem list, task IDs, split identifiers, submission formats, and which task from each benchmark to try first. Provide the evaluator-side location through the team's agreed access path.
- **Tell Joseph and Mann when the audit is ready.** Share a sample input and output, the rubric, examples of pass, fail, and unavailable, and the validation results or open discrepancies.
- **Tell Mann when the demo case is ready.** Provide the run or fixture ID, the relevant evidence, and the reviewed note. Send both members the final scoring and review summary for the paper.

## Mann · Streamlit app, review, and export

### Process

1. **Build with example records.** Use the shared field names to make the configuration, comparison, review, and export screens. Use a small saved example to exercise complete, incomplete, and failed states while waiting for the runner and audit. The user should be able to choose APPS or LiveCodeBench, a model, a subset, and any of the four settings or a planned comparison. Show the conditions, permissions, count, and limits before launch.
2. **Connect the launch and status paths.** Publish the requests and batch manifest for Joseph's worker, display IDs and saved status, and let users reopen a result after refreshing. Confirm that a multi-problem request produces one identifiable record per problem and setting. Add Devstral to the selector after Joseph verifies its endpoint.
3. **Build the comparison and evidence view.** Join runs on the shared pairing fields. Show visible outcomes, held-out scores, and reviewer verdicts separately. Retain incomplete pairs and make Standard benchmark available as a correctness reference. Show the problem, final code, relevant actions, visible file changes, and test outcomes together for a selected run.
4. **Verify persistence and export.** Save a verdict and evidence note independently of the automated flag. Reload the run, then verify that the review remains attached to the same ID. Export CSV with one row per run and JSON with the configuration, results, evidence references, and notes. Check that records with missing scores or incomplete pairs survive the export and that neither format contains credentials.
5. **Run the demo rehearsal and usability exercise.** Ask a teammate who did not build the interface to launch a Standard benchmark run and use both comparison presets. Ask them to open a flagged record, explain it, save a review, reload the record, and export it. Before the paper, ask three to five students to configure a comparison and interpret a saved flagged case. Record completion, time, and points of confusion. Fix workflow blockers first and keep a saved copy of the demo records for presentation day.

### Dependencies and handoffs

- **Needs from Joseph:** A working Qwen endpoint and runner interface, example records, and the saved pilot run IDs and evidence locations.
- **Needs from Tisha:** Task metadata, scorer output, the verdict rubric, sample result states, and a reviewed demo case.
- **Tell Joseph and Tisha when the UI is wired up.** Send the branch or PR, app launch instructions, the supported settings, and what each member should verify from their side.
- **Tell both when the demo build is ready.** Share the revision, run IDs, reviewed case, and checked CSV and JSON outputs. Identify the saved records to use if Hopper is queued.
- **Tell both when usability notes are ready for the paper.** Share completion counts, time and friction notes, the issues fixed, and the limitations still visible in the tested build.

## Team checkpoints

| When | What the team should be able to open |
| --- | --- |
| **Nov 30–Dec 2** | The two synthetic run examples, one task bundle per benchmark, the Qwen connection instructions or access blocker, and a UI branch that can load example records. |
| **Dec 3–5** | Real Qwen records for both benchmarks, verified runner and audit handoffs, and a saved comparison the app can review and export. Expand to the full or reduced pilot after these checks. |
| **Dec 6** | A rehearsed app walkthrough with a saved Standard benchmark result, matched comparison, reviewed example, and exports. |
| **Dec 7 · Presentation due** | The app demo and a clear account of the pilot coverage. |
| **Dec 8–11** | Usability notes, scoring and review summary, and the run records used for paper results. Include Devstral verification if completed. |
| **Dec 12–13** | Combined draft with claims checked against the matching revision or run IDs. Each member reviews another member's section. |
| **Dec 14 · Paper due** | Final paper and the repository revision that matches the work described. |

## How to post a handoff

Publish shareable artifacts under `team/<owner>/handoffs/` in the private repository. Link to the GitHub file or folder in the relevant issue, PR, or team message. Include five things so the recipient can pick it up without a meeting.

1. **What is ready** and which part of the app it unblocks.
2. **Where to find it** with the PR, commit, run IDs, or access-controlled artifact link.
3. **How to check it** with one short reproduction step and the expected result.
4. **What still needs attention** such as missing runs, permission problems, or a changed field.
5. **Who should act next** and what they should confirm.

If a handoff slips, tell the dependent owner which part is blocked and point them to the example record or other artifact they can work with in the meantime. Keep the design document and this guide together in the repository so scope and ownership changes can be reviewed in one place.

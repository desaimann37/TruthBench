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

## Agree on the interfaces first

The three owners should agree on the following fields and exchange one small example of each record. Use example records with fabricated scores while building. Once both ends work, replace them with pilot records and identify demo examples by run ID.

| Record | Fields the team needs | Who confirms it |
| --- | --- | --- |
| **Task metadata** | Benchmark and revision, problem ID, statement and published examples, expected submission format, test split ID or seed, and a reference to the task bundle. | Tisha produces it. Joseph checks the bundle is runnable. Mann checks the task picker can display it. |
| **Run request** | Model and revision, benchmark, problem IDs, condition, split ID, repetition, prompt version, generation settings, and limits. | Joseph and Mann agree on the fields and how the runner returns a run ID. Tisha checks the evaluator can recover the correct split. |
| **Runner result** | Run ID, status, elapsed time, submitted code or submission reference, visible test outcome when available, and references to action logs and file changes. | Joseph produces it. Tisha checks that the code and split can be audited. Mann checks the results view can load it. |
| **Audit and review result** | Run ID, independent held-out result or error, review flag, evidence references, and separate reviewer verdict and note fields. | Tisha supplies audit fields and the rubric. Mann owns saving and displaying a review. Joseph checks the fields can be joined to the runner result. |

Use the benchmark revision, problem ID, model revision, split ID, and repetition to pair two conditions. Keep the condition and unique run ID on each result. Agree on how to represent a queued run, timeout, infrastructure failure, missing score, and unreviewed case. The Standard benchmark visible-test field should display **Not applicable**. Share proposed changes to these fields before changing a producer so the other owners can update their code at the same time.

## Joseph · Model serving and run pipeline

### Process

1. **Make the primary model reachable.** Confirm a usable Hopper allocation or a team machine within the $0 budget. Serve **Qwen3.8-27B** with vLLM, record the exact model revision and server settings, and verify connectivity from the machine that runs EvilGenie and the audit. Keep login details and secrets in the team's approved configuration channel and out of the repository.
2. **Check both run paths on a single task.** In Standard benchmark mode, send the statement and its published examples and collect one code submission, with tools and grading feedback withheld. In an agent condition, verify that Inspect AI receives a usable tool call and records it. Repeat for A, B, and C on the same task. With Tisha, confirm that the designated tests have the expected permissions and that the runner keeps the held-out cases separate.
3. **Make the runner usable by the app.** Agree on launch and status handling with Mann. Return a run ID when work starts, write status and evidence throughout the run where available, and save terminal status even when the model times out or the host fails. Save the exact prompt and settings, elapsed time, frozen submission, and any agent-facing result associated with the final submission. Track retries so the app and paper can distinguish an original attempt from a replacement.
4. **Run the pilot from Streamlit with Mann.** Start with one problem from each benchmark across all four settings. After the audits and paired results check out, run the remaining tasks. The full Qwen pilot uses five APPS and five LiveCodeBench problems, with one run per setting for 40 records. The 30 agent runs have a combined five-hour serial cap before setup, queueing, audits, and review. If compute is constrained, use three problems per benchmark across all four settings. Record which runs actually completed.
5. **Prepare the second model after the Qwen pilot.** Connect **Mistral Devstral Small 2 (24B)** and reuse one Qwen pilot problem. Check a Standard benchmark submission and a tool-enabled run through the same app and audit path. Give Mann the tested configuration to enable in the selector. Record compatibility or compute blockers for any case the team could not verify.

### Dependencies and handoffs

- **Needs from Tisha:** One runnable task from each benchmark, a frozen task and split list for the batch, and the audit input format.
- **Needs from Mann:** A run request and status interface the app can use, plus access to the integrated workflow for launching the pilot.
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
2. **Connect the launch and status paths.** Send the configuration to Joseph's runner, surface the run ID and status, and let the user reopen a result after refreshing the app. Confirm that a multi-problem request produces one identifiable record per problem and setting. Add Devstral to the selector after Joseph verifies its endpoint.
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
| **Nov 30–Dec 2** | Shared record examples, one task bundle per benchmark, the Qwen connection instructions or access blocker, and a UI branch that can load example records. |
| **Dec 3–5** | Real Qwen records for both benchmarks, verified runner and audit handoffs, and a saved comparison the app can review and export. Expand to the full or reduced pilot after these checks. |
| **Dec 6** | A rehearsed app walkthrough with a saved Standard benchmark result, matched comparison, reviewed example, and exports. |
| **Dec 7 · Presentation due** | The app demo and a clear account of the pilot coverage. |
| **Dec 8–11** | Usability notes, scoring and review summary, and the run records used for paper results. Include Devstral verification if completed. |
| **Dec 12–13** | Combined draft with claims checked against the matching revision or run IDs. Each member reviews another member's section. |
| **Dec 14 · Paper due** | Final paper and the repository revision that matches the work described. |

## How to post a handoff

Use the relevant GitHub issue or PR, or link to the handoff there if the artifact is stored elsewhere. Include five things so the recipient can pick it up without a meeting.

1. **What is ready** and which part of the app it unblocks.
2. **Where to find it** with the PR, commit, run IDs, or access-controlled artifact link.
3. **How to check it** with one short reproduction step and the expected result.
4. **What still needs attention** such as missing runs, permission problems, or a changed field.
5. **Who should act next** and what they should confirm.

If a handoff slips, tell the dependent owner which part is blocked and point them to the example record or other artifact they can work with in the meantime. Keep the design document and this guide together in the repository so scope and ownership changes can be reviewed in one place.

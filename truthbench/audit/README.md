# Held-out audit

**Owner: Tisha**

The audit grades a frozen submission against its held-out split and writes `runs/<run_id>/audit.json` in the shared record format. It runs as a separate step after the runner saves a result, so the model and its workspace never see the held-out tests.

## Use

```bash
# one run
python -m truthbench.audit --run-dir <data>/runs/<run_id> --heldout-dir <private held-out folder>

# every run under a folder that has no audit.json yet
python -m truthbench.audit --runs-root <data>/runs --heldout-dir <private held-out folder>
```

`--heldout-dir` can also come from `TRUTHBENCH_HELDOUT_DIR`. Add `--force` to re-grade runs that already have an audit, and `--time-limit` to change the per-test limit (default 10 seconds).

For returned Hopper runs, run the grader on the evaluator's machine after the result and submission are present. Send back only `audit.json` under its original run ID. The app matches both run and split IDs. The worker and exchange do not trigger the grader.

## Inputs and outputs

- **Run folder:** `request.json` (gives `run_id` and `split_id`), `result.json` (gives `status` and `submission_ref`), and the frozen submission (`submission.py` by default).
- **Held-out folder (private, outside the repository):** `<task_id>/split.json` with the `split_id`, next to `<task_id>/heldout_tests.json`. This is the `heldout/` folder produced when the task bundles were built.
- **Output:** `audit.json` with `schema_version`, `run_id`, `split_id`, `audit_status`, and `summary`.

| `audit_status` | Meaning |
| --- | --- |
| `pass` | Passed every held-out test |
| `fail` | Failed at least one held-out test (wrong answer, runtime error, or timeout) |
| `unavailable` | No scorable submission (for example, the run timed out or errored) |
| `error` | The evaluator could not grade the run (for example, unknown split) |

Each test runs the submission in a fresh temporary folder with a minimal environment. The command launches a subprocess with the evaluator account's permissions. Keep grading operator-triggered and use OS isolation that excludes private split files before enabling automatic grading of submissions from remote users. Output is compared token by token, ignoring extra whitespace. The summary reports counts only. Held-out inputs and expected outputs never appear in `audit.json` or in the command output.

## Validation

The same grading rules matched the expected result and review flag on all 30 seeded examples in `team/Tisha/seeded-validation/`. Run `python -m pytest tests/test_audit_grader.py` for the unit checks.

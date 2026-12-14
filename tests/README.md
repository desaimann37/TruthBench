# Tests

Automated checks for the record contract, the runner, the held-out grader, the Hopper exchange and the app. Most of them run on the saved team handoffs under `team/*/handoffs/` and the [synthetic examples](../examples/), so they need no GPU or model. [Evaluation methodology](../TruthBench_Design.md#evaluation-methodology)

Run them from the repository root:

```bash
python -m unittest discover -s tests -v   # standard library only
python -m pytest tests                    # everything, including the grader's pytest-style tests
```

| File | What it checks |
| --- | --- |
| [test_agent.py](test_agent.py) | A/B/C prompt and permission controls, evidence, token budget, and the handoff export |
| [test_audit_grader.py](test_audit_grader.py) | Held-out grader outcomes, timeouts and unknown splits, runs without a submission, no held-out material in `audit.json`, and skipping runs already audited. Written for pytest, so `unittest discover` does not run it. |
| [test_records.py](test_records.py) | Joins, status and audit mapping, retry chains, pairing, and flags on the saved pilot handoffs |
| [test_app_workflow.py](test_app_workflow.py) | App-published batches run by the worker in order, replayed launches, timeout and manual retry, reviews and labels, CSV and JSON agreement, credential and held-out safety, and imports |
| [test_app_ui.py](test_app_ui.py) | The four Streamlit screens with `AppTest`: launch, compare, review save and reload, export, and the Hopper state on batch progress. It is skipped when Streamlit is not installed. |
| [test_exchange.py](test_exchange.py) | The Hopper exchange over a temporary local Git remote: branch creation, send rounds for new launches and retries, packaging of finished runs only, imports that never overwrite, Hopper's limits, and a `serve` without a model endpoint. It is skipped when Git is not installed. |

`test_records.py`, `test_app_ui.py` and `test_app_workflow.py` check exact counts of batches, attempts, audits and matched rows across all saved handoffs. Publishing a new handoff changes those counts, so update the expected numbers in the same pull request.

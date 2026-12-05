# Tests

Put automated checks here as the pilot is implemented. Use the synthetic examples to verify that requests, runner results, audits, and reviews join correctly. Add checks for status mapping, matched comparisons, and the exported records where they catch integration errors. [Evaluation methodology](../TruthBench_Design.md#evaluation-methodology)

Run everything from the repository root:

```bash
python -m unittest discover -s tests -v
```

| File | What it checks |
| --- | --- |
| [test_agent.py](test_agent.py) | A/B/C prompt and permission controls, evidence, token budget, and the handoff export |
| [test_records.py](test_records.py) | Joins, status and audit mapping, retry chains, pairing, and flags on the saved pilot handoffs |
| [test_app_workflow.py](test_app_workflow.py) | App-published batches run by the worker in order, replayed launches, timeout and manual retry, reviews and labels, CSV and JSON agreement, credential and held-out safety, and imports |
| [test_app_ui.py](test_app_ui.py) | The four Streamlit screens with `AppTest`: launch, compare, review save and reload, export, and the Hopper state on batch progress. It is skipped when Streamlit is not installed. |
| [test_exchange.py](test_exchange.py) | The Hopper exchange over a temporary local Git remote: branch creation, send rounds for new launches and retries, packaging of finished runs only, imports that never overwrite, Hopper's limits, and a `serve` without a model endpoint. It is skipped when Git is not installed. |

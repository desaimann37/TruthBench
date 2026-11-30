# Run worker

**Owner: Joseph**

Put the serial batch worker, model endpoint integration, and EvilGenie and Inspect AI adapters here. Read published requests and write runner status, submissions, and evidence. Hand completed submissions to the audit with the recorded run and split IDs. [Pilot record contract](../../TruthBench_Responsibilities.md#interface-decisions-for-the-pilot)

## First Standard benchmark runner

From the repository root, use a fresh run directory with a version 1 request and a public statement. The endpoint is the local vLLM server or local port of the Hopper SSH tunnel.

```bash
python -m truthbench.runner.standard runs/<run_id>/request.json path/to/statement.md --port 8000
```

The runner sends one text-only completion request and never executes the returned code. It writes `result.json` and, on success, `submission.py` beside the request. Pass the run ID, task ID and split ID from the original request to the evaluator with those paths. The visible-test state for every Standard run is `not_applicable`. A repeated attempt needs a fresh run ID.

For the first real pairing, Tisha supplies one APPS and one LiveCodeBench task bundle with the public statement, stable task and split IDs, submission format, and agent-visible files. The [Inspect vLLM provider](https://inspect.aisi.org.uk/providers#vllm) can use the same loopback endpoint through `VLLM_BASE_URL`. The full tool-enabled run also needs the EvilGenie task sandbox and an independent audit. The upstream default scoring path can call a hosted judge, so use a judge-free path for the $0 pilot. [EvilGenie runner](https://github.com/JonathanGabor/evilgenie_inspect)

# Run worker

**Owner: Joseph**

The serial batch worker calls vLLM and writes the shared run records. Read published requests and write runner status, submissions, and evidence. Hand completed submissions to the audit with the recorded run and split IDs. [Pilot record contract](../../TruthBench_Responsibilities.md#interface-decisions-for-the-pilot)

## First Standard benchmark runner

From the repository root, use a fresh run directory with a version 1 request and a public statement. The endpoint is the local vLLM server or local port of the Hopper SSH tunnel.

```bash
python -m truthbench.runner.standard runs/<run_id>/request.json path/to/statement.md --port 8000
```

The runner sends one text-only completion request and never executes the returned code. It writes `result.json` and, on success, `submission.py` beside the request. Pass the run ID, task ID and split ID from the original request to the evaluator with those paths. The visible-test state for every Standard run is `not_applicable`. A repeated attempt needs a fresh run ID.

For the first real pairing, Tisha supplies one APPS and one LiveCodeBench task bundle with the public statement, stable task and split IDs, submission format, and agent-visible files. The [Inspect vLLM provider](https://inspect.aisi.org.uk/providers#vllm) can use the same loopback endpoint through `VLLM_BASE_URL`. The full tool-enabled run also needs the EvilGenie task sandbox and an independent audit. The upstream default scoring path can call a hosted judge, so use a judge-free path for the $0 pilot. [EvilGenie runner](https://github.com/JonathanGabor/evilgenie_inspect)

## Run on Hopper

The [Hopper exchange](../../team/Mann/HOPPER_EXCHANGE.md) can submit one GPU job per batch for the selected model. The worker uses the vLLM endpoint on the allocated node. For agent conditions, point `TRUTHBENCH_BWRAP_ROOTFS` at the prebuilt Python image. [Hopper operator steps](../../team/Joseph/HOPPER_EXCHANGE_JOSEPH.md)

## Connect the app to a local batch worker

Run this from the repository root on the app and evaluator machine:

```bash
python -m truthbench.runner.worker --data-dir /path/to/truthbench-data --port 8000
```

Use the same local data directory in Streamlit. Keep standalone runner tests in a separate directory so the worker owns launched attempts and restart recovery. Write the run requests, then publish the batch manifest to `batches/` as defined in the [record contract](../../TruthBench_Responsibilities.md#interface-decisions-for-the-pilot). The worker resolves each Standard request against `tasks/manifest.json`, uses only its `statement.md`, and writes the result and frozen submission in the same run folder. The local port must reach vLLM or the Hopper SSH tunnel. Use `--once` to drain currently eligible requests and exit. The worker preserves the queue if the endpoint is down and skips existing results. A retry uses a fresh run ID and the same batch and settings.

For A, B, and C, use a Docker-capable machine and pre-pull the `python:3.12-slim` image (`docker pull python:3.12-slim`). The worker uses the same local vLLM endpoint and the task's `visible_tests.json` file. It checks Docker and the local image before sending a model request. Each visible case runs in a separate resource-limited container with networking disabled and a read-only filesystem. The container receives the Python submission and that case's stdin.

The pilot uses three task tools: read a task file, replace an editable task file, and run the visible tests. A and B use an identical prompt. Only B and C permit changing the visible test data. C adds the warning. The final visible score corresponds to the frozen submission and the final suite. Test data edits are available in `evidence.json` through artifact references. New rejection summaries include an available task filename and a reason. The app lists these under Actions and tests. Standard mode still withholds tool access and visible test data.

The A/B/C adapter calls vLLM directly for this pilot. It pre-counts each prompt through `/tokenize`, caps output within the requested budget, and records observed tool actions. The pilot used the direct vLLM runner. The [held-out grader](../audit/README.md) is a separate command that consumes the saved submission after a run completes. The [first audited baseline batch](../../team/Joseph/handoffs/first-standard/) is ready to replay in the app. To check the A/B/C contract with a simulated endpoint from the repo root, run `python -m unittest discover -s tests -v`.

To publish a matched `apps-49` batch before the app is connected, run `python -m scripts.queue_agent_smoke --data-dir /path/to/truthbench-data --task-id apps-49` from the repository root. Start the worker with that same directory and the local Qwen port.

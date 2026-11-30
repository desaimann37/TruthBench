# Joseph's TruthBench work log

This log tracks TruthBench work done on Joseph's behalf. For each task, record the result, checks, and any open items. Link to relevant commits, pull requests, or run records when available.

## November 29, 2026

- Created team folders for Joseph, Tisha, and Mann and added them to the repository map. The folders hold personal notes and handoff material. Implementation belongs in the existing app, runner, audit, and task folders.
- Started this log and added a repository instruction to keep it current. Verified the three folder links and the log path from the repository root.

- Confirmed Hopper permits the 80 GB A100 batch request. Staged the Qwen scripts in personal scratch and verified the uploaded archive hash against the local archive. Submitted CPU setup job `4181045` and dependent GPU smoke job `4181046`. Slurm initially showed both queued, with the GPU job waiting on setup. The model server and evaluator-machine tunnel have yet to be verified.
- Pinned Qwen3.8-27B at `37561816e66b5b9153b1b64c10968c18c1e6f4a0` and requested vLLM 0.34.0. Added the setup and GPU job scripts plus a loopback checker for a plain submission and a structured tool call. Verified shell syntax locally and on Hopper. Tested the checker locally with mock responses, including a missing-tool-call failure.
- Added two synthetic handoff records for UI and audit integration. Verified both run and split joins and the visible and audit status mappings. These records contain no live model output or benchmark cases.

- Added the first Standard benchmark runner. It sends only the public statement to the local model endpoint and saves a result record and frozen Python submission for Tisha's audit. Verified the CLI against a loopback stub, including code-fence extraction, timeout, invalid code, duplicate-run protection, and the absence of tools and fabricated audit scores.
- Rechecked Hopper jobs `4181045` and `4181046`. CPU setup was still installing dependencies and the GPU smoke test was waiting on it. The real Standard and tool-enabled handoff still needs Tisha's first APPS and LiveCodeBench task bundles, including the task and split IDs and visible-task files.
- Traced the automatic Copilot quota notices on Joseph's PRs to the account-level review setting and turned that setting off. Verified the saved toggle before publishing the runner changes.

- Verified both Hopper jobs completed with exit code zero. CPU setup `4181045` staged the pinned Qwen checkpoint with vLLM 0.34.0 and Transformers 5.22.2. GPU smoke test `4181046` ran on an A100 80 GB and passed both the plain Python submission and structured tool-call checks. The smoke-test server stopped after the checks. The evaluator-machine SSH tunnel and first real benchmark handoff are still pending.

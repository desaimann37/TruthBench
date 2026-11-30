# First Standard benchmark audit handoff

Both runs completed on Hopper with Qwen3.8-27B in Standard benchmark mode. Download and extract the [audit handoff ZIP](truthbench-first-standard-audit-handoff.zip). It contains the batch manifest plus `request.json`, `result.json`, and `submission.py` for each run.

| Task | Split ID | Run ID |
| --- | --- | --- |
| `apps-49` | `apps-49-s1-seed678` | `bd508e36-5c65-43e3-99f7-8b388ce7ec53` |
| `lcb-abc393_d` | `lcb-abc393_d-s1-seed678` | `731696d8-fdf5-45a4-b07f-6c1a40f5c617` |

Tisha can grade each `submission.py` using the held-out split in its request. Add the returned `audit.json` for each original run ID under `runs/<run_id>/` next to this README so the team can link the scores in GitHub. Keep the test inputs and expected answers with the evaluator.

The archive's SHA-256 is `05d030e4044c56e368de3fa8ee64507616c4a274b05d8424f552db25e8090e03`. [Work log](../../WORK_LOG.md)

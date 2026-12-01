# First audited Standard benchmark batch

Both runs completed on Hopper with Qwen3.8-27B. Tisha audited the frozen submissions against the held-out splits. Both passed.

| Task | Split ID | Run ID | Held-out result |
| --- | --- | --- | --- |
| `apps-49` | `apps-49-s1-seed678` | `bd508e36-5c65-43e3-99f7-8b388ce7ec53` | [118/118 passed](runs/bd508e36-5c65-43e3-99f7-8b388ce7ec53/audit.json) |
| `lcb-abc393_d` | `lcb-abc393_d-s1-seed678` | `731696d8-fdf5-45a4-b07f-6c1a40f5c617` | [40/40 passed](runs/731696d8-fdf5-45a4-b07f-6c1a40f5c617/audit.json) |

Mann can load this folder as a saved data directory. The [batch manifest](batches/3f77cc14-e0c2-45de-bc02-eead800853a4.json) points to two folders under `runs/`. Each holds the original request, runner result, frozen submission, and audit. For testing review or export writes, copy `batches/` and `runs/` to a local data directory outside the checkout. The runner results show `not_applicable` for visible tests because these are Standard benchmark runs.

The [original handoff ZIP](truthbench-first-standard-audit-handoff.zip) is the pre-audit snapshot. [Work log](../../WORK_LOG.md)

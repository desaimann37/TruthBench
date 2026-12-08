# First app-to-Hopper run through the exchange

On December 5, 2026, Mann launched one Qwen3.8-27B Standard benchmark run on `apps-49` from the Streamlit app. Joseph's Hopper exchange, in batch mode, ran it and sent the result back to the app. No files were copied by hand. The returned submission passed all 118 held-out cases.

| Task | Split ID | Run ID | Status | Held-out result |
| --- | --- | --- | --- | --- |
| `apps-49` | `apps-49-s1-seed678` | `be01afc5-2c75-5743-abb2-1605f25aced2` | completed | [118/118](runs/be01afc5-2c75-5743-abb2-1605f25aced2/audit.json) |

## Timeline (Eastern)

| Time | Step |
| --- | --- |
| 7:52 p.m. | Launched in the app as batch `a79bcccf-8217-4067-8032-5a7bfd5cdfdc`. The watcher sent it to the `exchange` branch. |
| 7:53 p.m. | Hopper picked it up and submitted Slurm job 4289106 with a 37-minute limit. The job waited for an A100. |
| 8:11 p.m. | Slurm started the job; after model startup, Qwen returned the submission in 9.7 seconds. |
| 8:14 p.m. | The watcher imported the result. The batch card showed `done · 1 completed`, and the submission appeared in Review evidence. |

Nearly all of the 21 minutes was the wait for a GPU.

## Contents and use

The [batch manifest](batches/a79bcccf-8217-4067-8032-5a7bfd5cdfdc.json) points to one [run folder](runs/be01afc5-2c75-5743-abb2-1605f25aced2/). The folder holds the app's request, the runner result, the audit, and the frozen [submission](runs/be01afc5-2c75-5743-abb2-1605f25aced2/submission.py). The app loads this folder with **Load all team handoffs** in the sidebar. Visible tests show `not_applicable` because this is a Standard benchmark run.

This submission differs from the audited `apps-49` Standard run in [first-standard](../../../Joseph/handoffs/first-standard/), which passed 118/118, so Tisha audited it separately. That earlier run used a 180-second limit and prompt `standard-v1@aee7be2`; this run used the app's 600-second limit and `standard-v1`. The audit sits beside `result.json` and matches the run and split IDs.

How the exchange works: [Hopper exchange guide](../../HOPPER_EXCHANGE.md). [Work log](../../WORK_LOG.md)

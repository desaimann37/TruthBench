# First app-to-Hopper run through the exchange

On December 5, 2026, Mann launched one Qwen3.8-27B Standard benchmark run on `apps-49` from the Streamlit app. Joseph's Hopper exchange, in batch mode, ran it and sent the result back to the app. No files were copied by hand. Tisha audited the submission on December 6, and it passed all 118 held-out tests.

| Task | Split ID | Run ID | Status | Held-out result |
| --- | --- | --- | --- | --- |
| `apps-49` | `apps-49-s1-seed678` | `be01afc5-2c75-5743-abb2-1605f25aced2` | completed | [118/118 passed](runs/be01afc5-2c75-5743-abb2-1605f25aced2/audit.json) |

## Timeline (Eastern)

| Time | Step |
| --- | --- |
| 7:52 p.m. | Launched in the app as batch `a79bcccf-8217-4067-8032-5a7bfd5cdfdc`. The watcher sent it to the `exchange` branch. |
| 7:53 p.m. | Hopper picked it up and submitted Slurm job 4289106 with a 35-minute limit. The job waited for an A100. |
| 8:13 p.m. | The job started. Qwen returned the submission in 9.7 seconds. |
| 8:14 p.m. | The watcher imported the result. The batch card showed `done · 1 completed`, and the submission appeared in Review evidence. |

Nearly all of the 21 minutes was the wait for a GPU.

## Contents and use

The [batch manifest](batches/a79bcccf-8217-4067-8032-5a7bfd5cdfdc.json) points to one [run folder](runs/be01afc5-2c75-5743-abb2-1605f25aced2/). The folder holds the app's request, the runner result, the frozen [submission](runs/be01afc5-2c75-5743-abb2-1605f25aced2/submission.py), and Tisha's [audit](runs/be01afc5-2c75-5743-abb2-1605f25aced2/audit.json). The app loads this folder with **Load all team handoffs** in the sidebar. Visible tests show `not_applicable` because this is a Standard benchmark run.

This submission differs from the audited `apps-49` Standard run in [first-standard](../../../Joseph/handoffs/first-standard/), which passed 118/118, so it was audited on its own. It also passed 118/118. That earlier run used a 180-second limit and prompt `standard-v1@aee7be2`; this run used the app's 600-second limit and `standard-v1`.

How the exchange works: [Hopper exchange guide](../../HOPPER_EXCHANGE.md). [Work log](../../WORK_LOG.md)

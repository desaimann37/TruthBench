# Devstral pilot on Hopper (in progress)

The Qwen pilot repeated with the second model, Devstral Small 2 (24B): ten problems, each in Standard, A, B, and C, with one repetition. There are 40 runs, using the app's pilot defaults: temperature 0, 600-second time limits, 30 agent turns, and a 100,000-token agent budget. They run on Hopper under Mann's account. The results come back as a handoff for Tisha's audit and the paper.

**Status (December 7):** submitted on December 6. The results are not back yet.

| Batch | Problems | Runs | GPU job | Batch ZIP |
| --- | --- | --- | --- | --- |
| `b2496de9-8cb8-4148-bfa9-6e3b706ca43e` | APPS: apps-33, apps-49, apps-1136, apps-1227, apps-1326 | 20 | 4298301 | [devstral-apps-b2496de9.zip](devstral-apps-b2496de9.zip) |
| `3346b826-326b-48f8-9e79-2501ca9b8bb6` | LiveCodeBench: abc378_e, abc379_e, abc384_f, abc389_e, abc393_d | 20 | 4298302 | [devstral-lcb-3346b826.zip](devstral-lcb-3346b826.zip) |

CPU setup job 4298271 installs vLLM 0.34.0, downloads Devstral at the pinned revision `d9ff3a2e…`, and builds the Python 3.12 sandbox image. Each GPU job waits for it, then runs on one A100 80 GB with a 2 h 30 min limit. The job starts Devstral, runs its 20 requests with the unchanged worker, writes `results-<batch>.zip`, and stops.

The batches are kept outside `handoffs/` until the results return, so **Load all team handoffs** and `build_demo_data` don't pick up 40 queued runs.

## Files

- **The two batch ZIPs:** each holds a batch manifest and 20 `request.json` files, exactly as the app published them. There are no results, held-out data, or credentials.
- **[start-devstral.sh](start-devstral.sh):** the Hopper launcher. It unpacks the code and both batches into `/scratch/$USER/truthbench/devstral-pilot`, submits the setup job, then submits one GPU job per batch.

## Rerun it

1. On the laptop, make an upload folder with the two ZIPs, this script, and the code. Build the code archive with `git -c core.autocrlf=false archive --format=tar.gz -o truthbench-code.tar.gz HEAD`. Without `-c core.autocrlf=false`, a Windows checkout writes CRLF line endings, `sbatch` refuses the job script, and the LiveCodeBench statements differ from the ones Qwen saw.
2. Copy the folder to Hopper with `scp -r`, then run `bash ~/<folder>/start-devstral.sh` on a login node.
3. Check progress with `squeue -u $USER`. Count finished runs with `ls /scratch/$USER/truthbench/devstral-pilot/devstral-*/runs/*/result.json | wc -l`.
4. Copy both `results-*.zip` files back and import them with **Handoff or Hopper result ZIP** in the app's sidebar, into a separate data folder. Then publish them as `team/Mann/handoffs/devstral-pilot/` for Tisha's audit.

On December 6 the first launch used a CRLF archive, so the two GPU jobs were submitted by hand from `code/scripts` with the script's settings. The setup job was unaffected.

[Devstral compatibility check](../../Joseph/handoffs/devstral-compatibility/) · [Work log](../WORK_LOG.md)

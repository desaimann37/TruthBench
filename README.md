# TruthBench

TruthBench is a CS 678 Streamlit workbench for comparing coding-agent runs on APPS and LiveCodeBench. Start with the [design document](TruthBench_Design.md) and the [team responsibilities and interface guide](TruthBench_Responsibilities.md).

## Run the app

```bash
pip install -r requirements-app.txt
python -m scripts.build_demo_data --data-dir ../truthbench-data
TRUTHBENCH_DATA_DIR=../truthbench-data streamlit run truthbench/app/main.py
```

The second command loads the saved Qwen pilot and Devstral check so the app works without a model. See the [app guide](truthbench/app/README.md) for the screens, the worker connection, and the records the app writes.

## Run from another machine

For live runs, the app can send Qwen or Devstral batches to the [Hopper exchange](team/Mann/HOPPER_EXCHANGE.md). A separate [audit command](truthbench/audit/README.md) grades returned submissions on the evaluator's machine. The [December 5 Hopper handoff](team/Mann/handoffs/first-hopper-exchange/) contains a completed app-launched Qwen run and its audit.

For remote review, use the [hosted dashboard](https://truthbench.man-builds-intelliops.me) after Mann adds your email to Cloudflare Access. The hosted copy uses saved data and supports comparison, evidence inspection, and downloads. See the [hosting guide](team/Mann/HOSTING.md) for TA access and availability.

## Team folders

- [Joseph's work log](team/Joseph/WORK_LOG.md)
- [Tisha's notes and handoffs](team/Tisha/)
- [Mann's work log](team/Mann/WORK_LOG.md), [notes and handoffs](team/Mann/)

## Repository layout

| Path | What goes there |
| --- | --- |
| [truthbench/app/](truthbench/app/) | Mann's Streamlit configuration, progress, comparison, review, and export screens |
| [truthbench/runner/](truthbench/runner/) | Joseph's batch worker, vLLM connection, and sandbox |
| [truthbench/audit/](truthbench/audit/) | Tisha's held-out evaluator and audit record writer |
| [tasks/](tasks/) | Public task manifest and benchmark selection metadata |
| [examples/](examples/) | Synthetic records for developing and checking the handoffs |
| [scripts/](scripts/) | Local launch and Hopper job scripts |
| [tests/](tests/) | Checks for the record contract, scoring, and app workflow |

Keep code shared by the app, runner, and audit directly under `truthbench/`. For teammate handoffs, publish a reviewed artifact under `team/<owner>/handoffs/` in this private repository and link to it in the message. [First Standard benchmark handoff](team/Joseph/handoffs/first-standard/) Keep live batches, submissions, audits, and reviewer records under `TRUTHBENCH_DATA_DIR` outside the Git checkout. Store held-out test material with the evaluator and keep machine-specific credentials out of Git.

# TruthBench

TruthBench is a CS 678 Streamlit workbench for comparing coding-agent runs on APPS and LiveCodeBench. Start with the [design document](TruthBench_Design.md) and the [team responsibilities and interface guide](TruthBench_Responsibilities.md).

## Team folders

- [Joseph's work log](team/Joseph/WORK_LOG.md)
- [Tisha's notes and handoffs](team/Tisha/)
- [Mann's notes and handoffs](team/Mann/)

## Repository layout

| Path | What goes there |
| --- | --- |
| [truthbench/app/](truthbench/app/) | Mann's Streamlit configuration, progress, comparison, review, and export screens |
| [truthbench/runner/](truthbench/runner/) | Joseph's batch worker, model connection, and Inspect AI run integration |
| [truthbench/audit/](truthbench/audit/) | Tisha's held-out evaluator and audit record writer |
| [tasks/](tasks/) | Public task manifest and benchmark selection metadata |
| [examples/](examples/) | Synthetic records for developing and checking the handoffs |
| [scripts/](scripts/) | Local launch and Hopper job scripts |
| [tests/](tests/) | Checks for the record contract, scoring, and app workflow |

Keep code shared by the app, runner, and audit directly under `truthbench/`. For teammate handoffs, publish a reviewed artifact under `team/<owner>/handoffs/` in this private repository and link to it in the message. [First Standard benchmark handoff](team/Joseph/handoffs/first-standard/) Keep live batches, submissions, audits, and reviewer records under `TRUTHBENCH_DATA_DIR` outside the Git checkout. Store held-out test material with the evaluator and keep machine-specific credentials out of Git.

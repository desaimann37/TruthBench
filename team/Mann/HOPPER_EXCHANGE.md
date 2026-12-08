# Run app batches on Hopper automatically

Mann launches a batch in the Streamlit app on a laptop. Joseph's Hopper session runs it on the A100. Each run's result appears in the app as soon as that run finishes. No one copies ZIP files by hand and there is no SSH tunnel. The two machines only talk to GitHub, through one extra branch of this private repository, using [scripts/exchange.py](../../scripts/exchange.py).

Step-by-step instructions:

- [What Mann does](HOPPER_EXCHANGE_MANN.md)
- [What Joseph does](../Joseph/HOPPER_EXCHANGE_JOSEPH.md)

## How it works

```text
 Mann's laptop                          GitHub: branch `exchange`          Hopper
 ─────────────                          ─────────────────────────          ──────
 Streamlit app ─ Launch ─► data dir                                         serve (login node, tmux)
 watch ─ sees new queued runs ─ push ─► outbox/<batch>.zip  ─── pull ─────► unpack to $SCRATCH/truthbench/exchange/<batch>/data
                                        outbox/<batch>.json                 run the worker inside the Qwen job (srun)
                                                                            or submit one GPU job per batch (sbatch)
 watch ◄─ pull ─ import, never ◄─────── results/<batch>.zip ◄── push ────── every finished run, as it finishes
          overwrites                    status/<batch>.json  ◄── push ────── waiting / running / done / failed
 app's batch progress refreshes every 5 s and shows the Hopper state line
```

1. **Launch.** Mann presses Launch in the app. As before, the app writes the requests and then the batch manifest into `TRUTHBENCH_DATA_DIR`.
2. **Send.** `exchange watch` runs next to the app. It sees the new queued runs, builds the same staging ZIP as the app's "Hopper staging ZIP" button, and pushes it to `outbox/` on the `exchange` branch.
3. **Run.** `exchange serve` runs on a Hopper login node. It pulls the branch and unpacks the batch into scratch. It then refuses anything outside the agreed limits (see [Limits](#limits-hopper-enforces)). Next it runs Joseph's existing worker unchanged (`truthbench.runner.worker --once`), either inside a running Qwen job with `srun --overlap` or as its own `sbatch` job through `hopper-qwen-serve.sbatch`.
4. **Stream back.** While the worker runs, `serve` checks every 15 s for runs with a final result and pushes them to `results/<batch>.zip`, with a one-line state in `status/<batch>.json`.
5. **Import.** `watch` pulls every 20 s and imports the results with the app's own importer. Existing files are never overwritten. The app's batch progress panel refreshes every 5 s, so runs flip from queued to completed without a reload. The panel also shows the Hopper state, e.g. `🛰️ Hopper round 1 · running · Slurm job 123 · 2 of 6 finished`.
6. **Retry.** Retrying a timeout or error on the Review page publishes a new request in the same batch. `watch` sends it as round 2 automatically. Hopper unpacks it into the same scratch folder, so the original attempts stay and only the retry runs.

The tool works in its own clone of the branch (`~/.cache/truthbench-exchange-repo` on the laptop, `$SCRATCH/truthbench/truthbench-exchange-repo` on Hopper). It never touches anyone's working checkout. The `exchange` branch has no common history with `main` and is never merged.

## What goes through GitHub, and what does not

| On the branch | Written by | Contents |
| --- | --- | --- |
| `outbox/<batch>.zip` | Mann's watcher | Batch manifest, every request in the batch, and any results the app already has with their submission, evidence, and visible-test files. |
| `outbox/<batch>.json` | Mann's watcher | Round number, model, queued run IDs and conditions, total wall-clock limit, time sent, optional note. |
| `results/<batch>.zip` | Hopper | Manifest plus every finished run: `request.json`, `result.json`, `submission.py`, `evidence.json`, `visible-tests-N.json`. These are the files `scripts.export_handoff` exports. |
| `status/<batch>.json` | Hopper | State, Slurm job ID, a short message, update time. |

These never go through the branch:

- `audit.json`: Tisha's held-out results.
- Reviews and independent labels.
- Credentials.
- Held-out tests.
- Raw model logs: `round-N.log` and `slurm-*.out` stay on Hopper.

The exchange publishes finished run records. The December 5 Qwen Standard run returned automatically and later passed 118/118 held-out cases. Devstral support is implemented, with a live app round trip still to verify. [Verified run](handoffs/first-hopper-exchange/)

## Who changes what

| | Mann (app, laptop) | Joseph (runner, Hopper) | Tisha (audit) |
| --- | --- | --- | --- |
| Code | Update the app checkout to `main`. | Update the Hopper checkout to `main`. | None. |
| Access | Add Joseph's Hopper public key as a **deploy key with write access**. | Create the key on Hopper and an SSH host alias for it. | None. |
| One-time | Create the `exchange` branch with the first `watch --create`. | Keep a persistent sandbox image and a small env file. | None. |
| Each session | Run the app and `exchange watch` with the same `TRUTHBENCH_DATA_DIR`. | Start `serve --sbatch` to pick up the requested model, or use a running model job and `serve --jobid …`. | Audit the frozen submissions as before. Results ZIPs are on the branch, or use the app's export. Return `audit.json` as a handoff ZIP and Mann imports it from the sidebar. |
| After the project | Delete the `exchange` branch and the deploy key. | Delete the key and `$SCRATCH/truthbench/exchange`. | None. |

## Two ways Joseph can run it

| | Live mode `serve --jobid <job>` | Batch mode `serve --sbatch` |
| --- | --- | --- |
| Model | One serving job started beforehand with `TRUTHBENCH_KEEP_SERVER=1`. Serves every batch for its model until the job ends. | `serve` submits `hopper-qwen-serve.sbatch` for each batch with `TRUTHBENCH_HOPPER_DATA_DIR`, `TRUTHBENCH_HOPPER_HANDOFF`, and the batch's model. The time limit is sized from the batch. |
| Latency | Under about a minute from Launch to "running". Model startup is paid once, before the session. | Slurm queue wait plus 5–10 minutes of model startup for every batch. |
| Use it for | Live testing, the demo rehearsal, usability sessions. | Large or overnight batches, or Devstral while a Qwen session is open. |
| Wrong model | A Devstral batch sent to a Qwen session shows `waiting · needs the devstral model`. It waits until a Devstral session or a batch-mode `serve` picks it up. | Uses the model the batch asks for. |

Both modes push results as runs finish. If the serving job ends or vLLM stops answering, the batch shows `waiting · The model endpoint is not answering`. Starting a new job and rerunning `serve` with the new job ID continues from where it stopped, and finished runs are not repeated.

## States you will see

`exchange status` on either machine, and the 🛰️ line on the app's batch card, show one of these:

| State | Meaning | What to do |
| --- | --- | --- |
| `sent, waiting for Hopper to pick it up` | The batch is on the branch and no `serve` has taken it yet. | Joseph starts or checks `serve`. |
| `running · submitted …` / `waiting for a GPU` | Batch mode: the job is queued in Slurm. | Wait. |
| `running · k of n finished` | The worker is running. Results arrive one run at a time. | Watch the app. |
| `waiting · needs the devstral model …` | The live session serves another model. | Joseph starts the matching job or a batch-mode `serve`. |
| `waiting · The model endpoint is not answering …` | The serving job ended or vLLM stopped. | Joseph starts a new job and reruns `serve`. |
| `done · 3 completed, 1 timeout` | Every run has a final result. | Review, retry, export. |
| `failed · …` | Refused by the limits, `sbatch` refused the job, the worker crashed, or a job ended early. The message says which. | Fix the cause, then Mann runs `send --batch <id>` to send the leftover runs again. |

## Rounds and retries

Each send of a batch is a new **round**. The watcher sends a new round only when the batch has queued runs that Hopper was not sent yet, such as a new launch or a retry. A manual `send --batch <id>` also re-sends runs left over from a failed or finished round. `send --force` re-sends in any case. On Hopper every round of a batch goes into the same scratch folder, so the worker skips runs that already have results and only runs what is new.

## Limits Hopper enforces

`serve` refuses a batch, with state `failed`, before it uses any GPU time if:

- it has more than 48 runs;
- a run allows more than 1,800 s of wall clock, 100 turns, or 200,000 total tokens;
- a run allows more than 16,384 output tokens;
- it asks for a model other than the two pinned ones.

The app's defaults are well inside these limits (600 s, 30 turns, 100,000 tokens, 4,096 output tokens). On the laptop, `watch` holds back batches with more than 20 queued runs so a mistaken "all problems, all settings" launch does not go out by itself. Send those on purpose with `send --batch <id>`. Change the limits only by agreement. They are `CAPS` in `scripts/exchange.py`.

## Timing

- **Launch → Hopper picks it up:** up to about 50 s. The watcher checks every 20 s and `serve` every 30 s.
- **Run finishes → visible in the app:** up to about 40 s. `serve` checks every 15 s, the watcher every 20 s, and the app refreshes every 5 s.
- **Run length:** Standard runs take about one to two minutes. Agent runs take up to their 10-minute limit, and the worker runs them one at a time. A four-setting batch on one problem can take about 35 minutes.
- **Qwen serving job startup:** 5–10 minutes. In live mode Joseph starts the job before the session.

## Code in this change

- [scripts/exchange.py](../../scripts/exchange.py) (new): `send`, `receive`, `watch`, and `status` for the app machine; `serve` for Hopper.
- [truthbench/app/publish.py](../../truthbench/app/publish.py): the Hopper staging ZIP now carries the submission, evidence, and visible-test files of results the app already has. Without them, `scripts.export_handoff` fails on a batch that comes back for a retry. This also fixes the manual file handoff.
- App: a 🛰️ Hopper line on each batch card in Configure and run, and the watcher command in the sidebar.
- Tests: [tests/test_exchange.py](../../tests/test_exchange.py) and a new UI test. The suite has 43 tests.
- Not changed: Joseph's worker, sandbox, `hopper-qwen-*.sbatch`, and `scripts.export_handoff`. Batch mode calls them exactly as [scripts/README.md](../../scripts/README.md#send-an-app-batch-to-hopper) describes.

## What has been tested, and what has not

Tested on Mann's laptop. A local bare Git repository stood in for GitHub, a stub of the vLLM API stood in for the model, and stand-in `sbatch`, `squeue`, and `srun` commands stood in for Slurm:

- local, live, and batch mode;
- a retry round through `scripts.export_handoff`;
- results streaming in one run at a time;
- an endpoint that stopped and then resumed;
- a Devstral batch sent to a Qwen session;
- a serving job that had ended;
- the app's batch card updating in a browser without a reload.

Not tested yet: the real Hopper pieces. That means `srun` into a real job, `sbatch`, bubblewrap, the login-node environment, and pushing to GitHub from Hopper. The first joint session below is the check.

## First joint session (dry run, about 30 minutes)

1. Joseph: one-time setup and `exchange status`, which prints `Nothing has been sent yet.`
2. Joseph: start a Qwen job with `TRUTHBENCH_KEEP_SERVER=1`, then `serve --jobid`, and message Mann.
3. Mann: `watch`, then launch **One run setting → Standard benchmark** on one APPS problem. Expect `running` within a minute and `done · 1 completed` a few minutes later. Open it in Review.
4. Mann: launch **A/B comparison** on the same problem. Results arrive one at a time and Compare pairs them.
5. Joseph: `scancel` the job during the next batch. Mann sees `waiting · The model endpoint is not answering`. Joseph starts a new job and reruns `serve`, and the remaining runs arrive.
6. Both: note job IDs, batch IDs, and anything odd in your work logs.

## Alternatives considered

- **SSH tunnel from the laptop to vLLM.** vLLM listens on the compute node's loopback, so this needs a two-hop tunnel through a login node that asks for a second factor. It drops when the job ends. Agent runs would also execute on the laptop, which needs Docker running.
- **Manual ZIP handoff.** The app's "Hopper staging ZIP" button and the sidebar ZIP import still work. They are the fallback if GitHub is unreachable from Hopper.
- **A separate private repository** instead of a branch. It works the same way: pass `--remote`. A branch is less setup.

## Cleaning up after the project

- `git push origin --delete exchange` (Mann).
- Remove the deploy key in GitHub settings (Mann).
- On Hopper, `rm -rf "$SCRATCH/truthbench/exchange" "$SCRATCH/truthbench/truthbench-exchange-repo"` and the SSH key (Joseph).

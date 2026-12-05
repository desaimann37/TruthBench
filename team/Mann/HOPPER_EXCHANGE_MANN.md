# Hopper exchange: Mann's steps

You launch batches in the app. A watcher next to the app sends them to Joseph's Hopper session through the `exchange` branch and imports each result as it finishes. You test everything live in the app. How it works: [the guide](HOPPER_EXCHANGE.md). Joseph's side: [Joseph's steps](../Joseph/HOPPER_EXCHANGE_JOSEPH.md).

All commands run in PowerShell from the root of your TruthBench checkout.

## One-time setup

### 1. Publish the code so Joseph can pull it

Done on December 5, 2026: [PR #25](https://github.com/desaimann37/TruthBench/pull/25). Joseph's Hopper checkout needs `scripts/exchange.py` from this branch. Push later changes the same way, after checking them locally.

```powershell
git switch mann/streamlit-app
git status --short          # check that no data folder (batches/, runs/) is listed
git add README.md requirements-app.txt scripts truthbench tests team/Mann team/Joseph/HOPPER_EXCHANGE_JOSEPH.md
git commit -m "Add the Streamlit app and the Hopper exchange"
git push -u origin mann/streamlit-app
```

Name the paths as above rather than using `git add -A`, so no app data folder is committed by mistake.

Open the pull request to `main` and tell Joseph the branch name. Joseph can use the branch before it is merged.

### 2. Give Joseph's Hopper key push access

Joseph sends one line starting with `ssh-ed25519`: the public key. In GitHub, open **desaimann37/TruthBench → Settings → Deploy keys → Add deploy key**:

- Title: `Joseph Hopper exchange`
- Key: paste the line
- Tick **Allow write access**

The key works only for this repository. Remove it after the project. Skip this step if Joseph already pushes to the repository from Hopper.

### 3. Pick the data folder

The app and the watcher must use the same folder. The simplest choice is the app's default, `.truthbench-data` in the checkout. It is ignored by Git and already holds your earlier test batch. Both commands use it when `TRUTHBENCH_DATA_DIR` is unset. To use another folder, set it in **both** terminals:

```powershell
$env:TRUTHBENCH_DATA_DIR = "$HOME\truthbench-data"     # use a full path, not a relative one
```

### 4. Create the exchange branch

Done on December 5, 2026. The first watcher run creates the `exchange` branch on GitHub. It has its own history and holds only the exchange folders.

```powershell
python -m scripts.exchange watch --create
```

Stop it with Ctrl-C once it prints `Created the exchange branch on the remote.` Then tell Joseph to run the check in Joseph's setup step 5.

## Each live test session

1. **Wait for Joseph's message**, e.g. "Hopper live: Qwen, job 1234567, until 6:30 pm". The serving job needs 5–10 minutes to start, so agree on a time.
2. **Terminal 1, the app:**

   ```powershell
   streamlit run truthbench/app/main.py
   ```

3. **Terminal 2, the watcher:**

   ```powershell
   python -m scripts.exchange watch
   ```

   It prints `Watching …`, then a line whenever something changes: `sent round 1`, `running · 1 of 2 finished`, `Imported 3 files for 1 run`, `done · …`.
4. **Launch in the app.** On **Configure and run**, pick the problems and setting and press **Launch batch**. Under **Batch progress**, the card shows `🛰️ Hopper round 1 · sent, waiting for Hopper to pick it up`. It changes to `running` within about a minute, and each run turns completed as it finishes. You do not need to reload.
5. **Review and compare** as results arrive. **Open in Compare** pairs A/B or B/C as soon as both sides exist.
6. **Retry** a timeout or error from **Review evidence → Attempt history**. The watcher sends it as round 2 automatically, and the retry joins the same attempt chain.
7. **When you are done**, stop the watcher with Ctrl-C and tell Joseph, so the GPU job can be released.

The watcher only sends runs launched **after** it started. Batches queued earlier, such as your first test launch `2866e035`, go out only when you ask:

```powershell
python -m scripts.exchange send --batch 2866e035-c3fe-4aca-b547-7d099818284e
```

To send everything already queued when the watcher starts, use `watch --include-existing`.

## Live test checklist

Use this for the first joint session. Record each item in your [work log](WORK_LOG.md).

- [ ] **Standard only**, one APPS problem: `done · 1 completed` within a few minutes. The submission shows in Review.
- [ ] **A/B comparison** on the same problem: the two runs arrive one at a time. Compare shows the pair, and Review shows any visible-test edits in B.
- [ ] **Retry:** retrying a timeout or error sends round 2. Attempt history shows the original and the retry, and Compare uses the retry once it has completed.
- [ ] **Endpoint loss:** Joseph cancels the job mid-batch. The card shows `waiting · The model endpoint is not answering`. After a new job and `serve`, the remaining runs arrive and nothing runs twice.
- [ ] **Replay:** pressing Launch again with the same settings does not create or send a second batch.
- [ ] **Export:** CSV and JSON include the new runs. Audits stay pending until Tisha's `audit.json` is imported.
- [ ] **Devstral:** a Devstral batch during a Qwen session shows `waiting · needs the devstral model` until Joseph serves Devstral.

## Do not

- Run the local worker (`python -m truthbench.runner.worker`) on the same data folder while using the exchange. Docker is not running on this laptop, so it would record errors that conflict with Hopper's results. The importer would keep your local copy and print `Kept the local file; Hopper's copy differs`.
- Edit or merge the `exchange` branch by hand. Only `scripts/exchange.py` writes to it.
- Launch more than 20 runs without meaning to. The watcher holds those back and prints the `send --batch` command to use.

## Other commands

```powershell
python -m scripts.exchange status                                # every sent batch and its Hopper state
python -m scripts.exchange receive                               # import results now, without the watcher
python -m scripts.exchange send --batch <batch_id>               # send one batch, e.g. leftovers after a failure
python -m scripts.exchange send --batch <batch_id> --force       # send again as a new round
python -m scripts.exchange send --batch <batch_id> --note "first live test"
```

## If something goes wrong

| You see | Do this |
| --- | --- |
| `The exchange branch is not on the remote yet` | Run `watch --create` once (setup step 4). |
| `git fetch failed` / push errors | Check `git ls-remote origin` works. The Git Credential Manager may need you to sign in again. |
| Card stays at `sent, waiting for Hopper to pick it up` | Joseph's `serve` is not running. Check with Joseph. |
| `failed · … is above the agreed limit` | The launch exceeded the limits in the guide. Launch with the defaults. |
| `failed · …` for any other reason | Read the message, fix the cause with Joseph, then `send --batch <id>` to send the runs still queued. |
| `Kept the local file; Hopper's copy differs` | A local worker wrote a result first. Keep the Hopper copy by moving the local `result.json` out of the run folder; the watcher imports Hopper's on its next check. |
| No 🛰️ line on the card | The watcher has not run yet on this machine, or `TRUTHBENCH_EXCHANGE_CACHE` differs between the app and the watcher. |

When the project ends: `git push origin --delete exchange`, then remove the deploy key in GitHub settings.

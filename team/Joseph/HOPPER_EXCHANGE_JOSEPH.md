# Hopper exchange: Joseph's steps

Mann launches batches in the app. Your `serve` session on Hopper picks them up from the `exchange` branch of this repository and runs them with your existing worker, then pushes each finished run back. Mann sees the results in the app as they finish. Nothing in the runner, the sandbox, or the job scripts changes. How it works and what travels: [the guide](../Mann/HOPPER_EXCHANGE.md). Mann's side: [Mann's steps](../Mann/HOPPER_EXCHANGE_MANN.md).

You need a Hopper checkout with `scripts/exchange.py`, push access to this repository from Hopper, a persistent sandbox image, and either a running model job for live mode or a batch-mode listener.

## One-time setup (about 20 minutes)

Run these in an authenticated Open OnDemand shell or a login-node SSH session.

### 1. Get the code

Use `main`. Joseph's existing checkout is `$SCRATCH/truthbench/exchange-main`. Source the exchange environment before pulling so Git uses the dedicated SSH configuration.

```bash
source ~/truthbench-exchange.env
cd "$SCRATCH/truthbench/exchange-main"
git pull --ff-only
git log -1 --oneline
```

For a fresh checkout, set up the SSH key and session environment below, then run `git clone --single-branch --branch main "$TRUTHBENCH_EXCHANGE_REMOTE" "$SCRATCH/truthbench/exchange-main"`.

### 2. Let Hopper push to the repository

`serve` pushes results while you are not at the keyboard, so it needs a key without a passphrase. Use a separate key that only works for this repository. Mann adds it as a deploy key and removes it after the project. If you already push to this repository from Hopper, skip to step 3 and set `TRUTHBENCH_EXCHANGE_REMOTE` to the URL you already use.

```bash
ssh-keygen -t ed25519 -N "" -C "truthbench exchange on hopper" -f ~/.ssh/truthbench_exchange
cat ~/.ssh/truthbench_exchange.pub     # send this one line to Mann; never send the private key
```

Save this as `~/.ssh/truthbench_exchange_config`. Joseph's existing configuration also pins GitHub's published host key.

```text
Host github-truthbench
    HostName github.com
    User git
    IdentityFile ~/.ssh/truthbench_exchange
    IdentitiesOnly yes
```

If outgoing port 22 is blocked, use `HostName ssh.github.com` and add `Port 443`. Once Mann confirms the key is added with write access, check it:

```bash
ssh -F ~/.ssh/truthbench_exchange_config -T github-truthbench
# Hi desaimann37/TruthBench! You've successfully authenticated, but GitHub does not provide shell access.
```

### 3. Keep a sandbox image

A, B, and C need `TRUTHBENCH_BWRAP_ROOTFS`. Build the image once in scratch instead of in a temporary pilot folder. Use the same command as [Run the APPS pilot directly on Hopper](../../scripts/README.md#run-the-apps-pilot-directly-on-hopper), inside any of your jobs:

```bash
export TRUTHBENCH_BWRAP_ROOTFS="$SCRATCH/truthbench/python-rootfs"
srun --jobid="$job_id" --overlap -N1 -n1 bash -lc '
    module load apptainer/1.4.1
    apptainer build --sandbox "$TRUTHBENCH_BWRAP_ROOTFS" docker://python:3.12-slim
'
```

### 4. Save the session settings

Create `~/truthbench-exchange.env`:

```bash
module load hosts/hopper gnu/12.3.0 python/3.11.7-cx
export GIT_SSH_COMMAND="ssh -F $HOME/.ssh/truthbench_exchange_config"
export TRUTHBENCH_EXCHANGE_REMOTE=git@github-truthbench:desaimann37/TruthBench.git
export TRUTHBENCH_BWRAP_ROOTFS="$SCRATCH/truthbench/python-rootfs"
export TB_PY="$SCRATCH/truthbench/vllm-env/bin/python"
unset TRUTHBENCH_HOPPER_DATA_DIR TRUTHBENCH_HOPPER_HANDOFF   # these turn a serving job into a one-shot batch job
```

### 5. Check

The `exchange` branch already exists on GitHub:

```bash
source ~/truthbench-exchange.env
cd "$SCRATCH/truthbench/exchange-main"
$TB_PY -m scripts.exchange status
# Lists existing exchange batches and their current states.
```

If you see `The exchange branch is not on the remote yet`, Mann has not run `watch --create` yet. A `git fetch failed` or `Permission denied` error points to step 2.

## Each live test session (live mode)

Use live mode whenever Mann is testing live, rehearsing the demo, or running usability sessions.

1. **Start the model about 10 minutes early.** Give the job enough time for the whole session.

   ```bash
   source ~/truthbench-exchange.env
   cd "$SCRATCH/truthbench/exchange-main/scripts"
   job_id=$(TRUTHBENCH_KEEP_SERVER=1 sbatch --parsable --time=03:00:00 hopper-qwen-serve.sbatch)
   squeue -j "$job_id"                 # wait for state R
   tail -f "slurm-$job_id.out"          # wait until both smoke checks pass, then Ctrl-C
   ```

   For Devstral, add `TRUTHBENCH_HOPPER_MODEL=devstral` before `sbatch` and pass `--model devstral` to `serve` below. You can also request `--gres=gpu:A100.40gb:1` as in the Devstral check.

2. **Start `serve` in tmux** so it survives a dropped connection. Note which login node you are on and reattach there with `tmux attach -t truthbench`.

   ```bash
   cd "$SCRATCH/truthbench/exchange-main"
   tmux new -s truthbench
   source ~/truthbench-exchange.env
   $TB_PY -m scripts.exchange serve --jobid "$job_id" --work-dir "$SCRATCH/truthbench/exchange"
   ```

   It first runs the sandbox check inside your job and prints `Sandbox check passed inside job …`. Then it checks the branch every 30 s.

3. **Tell Mann you are live**, for example: "Hopper live: Qwen, job 1234567, until 6:30 pm".

4. **While it runs**, each batch logs `running · k of n finished` and then `done · …`. The worker runs inside your job through `srun --overlap`, exactly like your manual pilot. `serve` itself only sleeps and runs `git`.

5. **When the session ends**, press Ctrl-C in tmux, then run `scancel "$job_id"`. A run that was in progress is marked interrupted the next time the worker starts, as usual.

If the job hits its time limit mid-batch, `serve` reports `waiting · The model endpoint is not answering` and stops. Start a new job, rerun step 2 with the new job ID, and the batch continues where it stopped.

## Unattended batches (batch mode)

For large or overnight batches, let `serve` submit one GPU job per batch through `hopper-qwen-serve.sbatch`. It uses the same variables as the manual file handoff and the model each batch asks for.

```bash
cd "$SCRATCH/truthbench/exchange-main"
tmux new -s truthbench-batch
source ~/truthbench-exchange.env
$TB_PY -m scripts.exchange serve --sbatch --work-dir "$SCRATCH/truthbench/exchange"
# extra sbatch options, if needed:  --sbatch-arg=--gres=gpu:A100.40gb:1
```

The time limit is 25 minutes plus 1.25 times the batch's total wall-clock limit, at least 35 minutes and at most 12 hours. Add `--once` to handle what is waiting and exit. Run only one `serve` at a time. A second one on the same work folder refuses to start.

## What you send back

Nothing by hand. The archive and status are pushed automatically. Please:

- Add a [work log](WORK_LOG.md) entry for each session with the job IDs, the batch IDs (`exchange status` lists them), and anything that went wrong.
- Keep raw logs on Hopper: `$SCRATCH/truthbench/exchange/<batch>/round-N.log` and `scripts/slurm-<job>.out`. They are not pushed.
- Audits are not part of the exchange. Tisha audits the frozen submissions as before.

## If something goes wrong

| You see | Do this |
| --- | --- |
| `Job … is not running` at start | The job is still pending or has ended. Check `squeue -j "$job_id"`. |
| `The sandbox check failed inside the serving job` | `TRUTHBENCH_BWRAP_ROOTFS` is unset or the image is missing. See setup step 3. |
| `Could not push to the exchange branch` | Check `ssh -T github-truthbench` and whether the deploy key has write access. |
| A batch shows `failed · … is above the agreed limit` | The launch exceeded the limits in the guide. Tell Mann; nothing ran. |
| `failed · sbatch refused the job` | Check partition and QOS. Pass `--sbatch-arg=…` if your account needs other options. |
| `failed · … See scripts/slurm-<job>.out` | Batch mode: read that file. Finished runs were still pushed. Mann re-sends the rest. |
| `Another serve is already using this work folder` | Another tmux window or login node is already serving. Use that one. |
| ORC asks you not to keep processes on login nodes | Run `serve` only during agreed test windows and stop it afterwards. It is idle between checks. |

When the project ends, delete `$SCRATCH/truthbench/exchange`, `$SCRATCH/truthbench/truthbench-exchange-repo`, `~/.ssh/truthbench_exchange*`, and the `github-truthbench` block in `~/.ssh/config`.

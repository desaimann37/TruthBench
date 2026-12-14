# Launch scripts

Scripts for loading saved runs into the app, serving a model on Hopper, checking the model endpoint, and moving app batches to Hopper and back. Machine-specific paths and credentials come from local configuration, never from this repository. [Pilot architecture](../TruthBench_Design.md#pilot-architecture)

| Script | Purpose |
| --- | --- |
| [build_demo_data.py](build_demo_data.py) | Merge every saved team handoff into one app data folder |
| [exchange.py](exchange.py) | Hopper exchange: `watch` next to the app, `serve` on Hopper |
| [hopper-qwen-setup.sbatch](hopper-qwen-setup.sbatch) · [hopper-qwen-serve.sbatch](hopper-qwen-serve.sbatch) | Hopper CPU setup job and GPU serving job (Qwen or Devstral) |
| [qwen_smoke.py](qwen_smoke.py) | Check that a model endpoint answers a plain completion and a tool call |
| [queue_agent_smoke.py](queue_agent_smoke.py) | Publish a comparison or compatibility check from the task manifest without the app |
| [export_handoff.py](export_handoff.py) | Export finished runs as a handoff, without raw logs or private audit data |

## Load saved records for the app

`build_demo_data` merges every saved team handoff into one app data directory, so the demo, rehearsals, and usability sessions do not wait on a model. It never overwrites an existing record and can be rerun. `--export` also writes the checked CSV, JSON, and summary files.

```bash
python -m scripts.build_demo_data --data-dir ../truthbench-data
python -m scripts.build_demo_data --data-dir ../truthbench-data --export team/Mann/handoffs/demo-build
```

## Qwen smoke test on Hopper

Run these commands from this directory on Hopper. The setup job installs the model-serving environment and downloads the pinned Qwen checkpoint into personal scratch. The GPU job waits for setup and checks both a plain completion and a structured tool call. It exits after the checks to release the GPU.

```bash
setup=$(sbatch --parsable hopper-qwen-setup.sbatch)
sbatch --dependency="afterok:${setup%%;*}" --kill-on-invalid-dep=yes hopper-qwen-serve.sbatch
```

The GPU job requests one A100 80 GB and binds vLLM to localhost on the allocated node. For a later integration session, set `TRUTHBENCH_KEEP_SERVER=1` when submitting the GPU job, then connect through an SSH tunnel and run `python qwen_smoke.py --port 8000` on the machine running the evaluator. Set `TRUTHBENCH_PORT` in the job and pass the corresponding forwarded port to the checker if needed. The checker parses a harmless Python submission and a synthetic tool call. It never executes model output.

[Hopper GPU jobs](https://wiki.orc.gmu.edu/mkdocs/Running_GPU_Jobs/) · [Qwen vLLM recipe](https://recipes.vllm.ai/Qwen/Qwen3.8-27B)

## Run the APPS pilot directly on Hopper

Use an authenticated Open OnDemand shell and a running Qwen allocation started with
`TRUTHBENCH_KEEP_SERVER=1`. Run the commands below from a TruthBench checkout on Hopper.
Set `job_id` to your own allocation. Use the same allocated node for setup and evaluation,
since the vLLM server listens on that node's loopback address.

```bash
pilot_dir=$(mktemp -d "$SCRATCH/truthbench/agent-pilot.XXXXXX")
export TRUTHBENCH_BWRAP_ROOTFS="$pilot_dir/python-rootfs"
srun --jobid="$job_id" --overlap -N1 -n1 bash -lc '
    module load apptainer/1.4.1
    apptainer build --sandbox "$TRUTHBENCH_BWRAP_ROOTFS" docker://python:3.12-slim
'
srun --jobid="$job_id" --overlap -N1 -n1 "$SCRATCH/truthbench/vllm-env/bin/python" -B \
    -c 'from truthbench.runner.sandbox import require_sandbox; require_sandbox(8)'
"$SCRATCH/truthbench/vllm-env/bin/python" -B -m scripts.queue_agent_smoke \
    --data-dir "$pilot_dir/results" --task-id apps-49
srun --jobid="$job_id" --overlap -N1 -n1 "$SCRATCH/truthbench/vllm-env/bin/python" -B \
    -m truthbench.runner.worker --data-dir "$pilot_dir/results" --port 8000 --once
```

Set `TRUTHBENCH_BWRAP_ROOTFS` only to an unpacked, trusted Python image. Bubblewrap
mounts it read-only in a separate network and filesystem for each test. The preflight
checks those conditions before any model submission executes. The local worker defaults
to Docker when the variable is unset. Copy only the batch manifests and run artifacts
into a team handoff, then have the audit owner check the frozen submissions.

## Run app batches on Hopper through the exchange

`exchange.py` automates the handoff below through the `exchange` branch of this repository. A watcher next to the app sends each launched batch and retry. A `serve` session on Hopper runs it with the worker, either inside a running Qwen job or as one `sbatch` job per batch, and pushes each finished run back. The watcher imports it, and the app updates while the batch runs.

```bash
python -m scripts.exchange watch                       # app machine, next to streamlit run
"$SCRATCH/truthbench/vllm-env/bin/python" -m scripts.exchange serve --jobid "$job_id" \
    --work-dir "$SCRATCH/truthbench/exchange"          # Hopper, in tmux
```

Guide: [How the Hopper exchange works](../team/Mann/HOPPER_EXCHANGE.md) · [Mann's steps](../team/Mann/HOPPER_EXCHANGE_MANN.md) · [Joseph's steps](../team/Joseph/HOPPER_EXCHANGE_JOSEPH.md)

## Send an app batch to Hopper

The app and the Hopper worker use the same batch and run IDs. This file handoff
can exercise the app's launch and result-loading paths while the direct connection
is being set up.

1. In Streamlit, publish a Qwen batch. Stage its `batches/<batch_id>.json` and each
   referenced `runs/<run_id>/request.json` in an otherwise empty data directory on
   Hopper, preserving the relative paths. Use the same public task manifest and
   task files on both machines.
2. On Hopper, set the three paths below and submit from the checkout's `scripts/`
   directory. The job starts Qwen, drains once, exports the batch, and stops Qwen.

   ```bash
   export TRUTHBENCH_HOPPER_DATA_DIR=/absolute/path/to/staged-data
   export TRUTHBENCH_HOPPER_HANDOFF=/absolute/path/to/results.zip
   export TRUTHBENCH_BWRAP_ROOTFS=/absolute/path/to/python-rootfs
   sbatch --time=00:45:00 hopper-qwen-serve.sbatch
   ```

   For a command-line run with the same schema, use
   `python -B -m scripts.queue_agent_smoke --data-dir /absolute/path/to/staged-data --task-id lcb-abc393_d`
   from the repository root before submission. All three agent attempts have a
   ten-minute limit. Allow time for model startup and use a longer allocation for
   a larger batch.

3. Download the job's result archive and unpack it to a staging directory.
   Match the batch and run IDs to the original app requests. Copy the returned
   result, submission, and evidence files into their matching folders under the
   app's `TRUTHBENCH_DATA_DIR`. Leave the original requests and any reviews or
   audits in place. The app should pick up the statuses on refresh.
4. Have Tisha add the held-out audit for each frozen submission separately.
   Confirm in Streamlit that the audit joins by run and split ID.

For rehearsal without a GPU, copy both the
[audited Standard handoff](../team/Joseph/handoffs/first-standard/) and the
[live APPS agent handoff](../team/Joseph/handoffs/first-agent-apps49/) into the
same empty data directory. Add the
[live LiveCodeBench agent handoff](../team/Joseph/handoffs/first-agent-livecodebench/)
to rehearse both benchmarks. Merge the `batches/` and `runs/` directories.
Together they give the app eight saved attempts with distinct IDs, with an
audited Standard baseline and three agent conditions per benchmark.

## Check Devstral compatibility

Use the same Hopper handoff to check Devstral Small 2 on one existing problem.
The batch helper uses the pinned Mistral revision. Stage the model's native
Mistral weights and tokenizer into the existing Hugging Face cache before
starting the GPU job. Run the download as a CPU job.

```bash
export HF_HOME="$SCRATCH/truthbench/hf"
"$SCRATCH/truthbench/vllm-env/bin/hf" download mistralai/Devstral-Small-2-24B-Instruct-2512 \
    --revision d9ff3a2e073c5593f4d4fef4513eb067e862839f \
    --exclude 'model-*.safetensors'
```

Create the two requests from the repository root, then submit the Hopper job
from `scripts/` with the output and sandbox variables described above.

```bash
python -B -m scripts.queue_agent_smoke --data-dir "$TRUTHBENCH_HOPPER_DATA_DIR" \
    --task-id apps-49 --model devstral --conditions standard a
export TRUTHBENCH_HOPPER_MODEL=devstral
cd scripts
sbatch --job-name=truthbench-devstral --gres=gpu:A100.40gb:1 --time=00:28:00 hopper-qwen-serve.sbatch
```

The [saved Devstral compatibility runs](../team/Joseph/handoffs/devstral-compatibility/) cover plain completion, structured tool use, Standard and A, and held-out audits. Devstral is available in the app. The [live Devstral Standard run](../team/Joseph/handoffs/devstral-live-exchange/) returned through the exchange and passed all 118 held-out cases. [Mistral model card](https://huggingface.co/mistralai/Devstral-Small-2-24B-Instruct-2512) · [vLLM tool calling](https://docs.vllm.ai/en/latest/features/tool_calling/#mistral-models-mistral)

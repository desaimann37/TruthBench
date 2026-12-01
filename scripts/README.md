# Launch scripts

Put scripts for starting the local app and worker, launching a Hopper model job, and checking that the model endpoint is reachable here. Document inputs and take machine-specific paths and credentials from local configuration. [Pilot architecture](../TruthBench_Design.md#pilot-architecture)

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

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

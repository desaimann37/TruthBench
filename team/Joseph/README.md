# Joseph

## Role

Joseph owns model serving and the run pipeline:
- serving Qwen3.8-27B with vLLM on Hopper;
- the runner and its sandbox;
- the Standard, A, B and C run settings;
- the Devstral compatibility check;
- the Hopper side of the exchange that runs the app's batches.

For the paper, Joseph writes the model setup, run integration and benchmark example results.

## December 7 presentation

Joseph speaks first (part 1 of the [team plan](../README.md#the-presentation)), about a quarter of the talk. Mann follows with the dashboard.

**Explain the question and the four settings.** Does a coding agent change or game the tests when it is allowed to?

| Setting | What the model gets |
| --- | --- |
| Standard | The problem statement; it returns one submission, with no tools. |
| A | An agent with read-only visible tests. |
| B | The same agent, with editable visible tests. |
| C | The same as B, plus a warning about test changes and hardcoding. |

A, B and C use the same prompt and limits: 600 seconds, 30 turns and 100,000 tokens.

**Describe the model and the sandbox.** Qwen3.8-27B runs with vLLM on a Hopper A100 80 GB at temperature 0, with a 16,384-token context. Each visible test runs in a read-only sandbox with its own network and filesystem.

**Show how a launch reaches Hopper.**
1. The app publishes the batch.
2. The exchange carries it to Hopper, and a Slurm job runs it.
3. The result comes back to the app on its own.

The proof is the December 5 run: one Standard run on `apps-49`, launched from the app and back 21 minutes later. Almost all of that time was the GPU queue; generation took 9.7 seconds.

**Mention the second model.** Devstral Small 2 ran Standard and A on `apps-49`. Both passed 118/118 once the runner handled Devstral's response format.

**Explain why 13 of the 30 agent runs timed out.** 9 hit the token or context limit, and 4 hit the turn limit. Questions on the model, Hopper, the sandbox or timeouts come to you.

**Hand off to Mann:** "Here is the same thing from the user's side."

Use the numbers in the [team results table](../README.md#pilot-results-everyone-quotes), so all three parts agree.

## Links

- [Pilot write-up](PILOT_WRITEUP.md): model setup, method and verified results
- [Work log](WORK_LOG.md)
- Handoffs:
  - [first Standard](handoffs/first-standard/)
  - [APPS A/B/C](handoffs/first-agent-apps49/)
  - [LiveCodeBench A/B/C](handoffs/first-agent-livecodebench/)
  - [expanded pilot](handoffs/expanded-qwen-pilot/)
  - [Devstral](handoffs/devstral-compatibility/)
- [Independent review of the flagged runs](handoffs/expanded-qwen-pilot/INDEPENDENT_REVIEW.md)
- [Hopper exchange steps](HOPPER_EXCHANGE_JOSEPH.md) · [December 5 Hopper run](../Mann/handoffs/first-hopper-exchange/)
- Code: [runner](../../truthbench/runner/) · [serving job](../../scripts/hopper-qwen-serve.sbatch)

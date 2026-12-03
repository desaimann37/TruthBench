"""Publish a comparison or compatibility check from the pilot manifest."""

import argparse
import json
from pathlib import Path
from uuid import uuid4

from truthbench.runner.worker import TASK_KEYS
from truthbench.runner.standard import utc_now, write_result


MODELS = {
    "qwen": ("Qwen/Qwen3.8-27B", "37561816e66b5b9153b1b64c10968c18c1e6f4a0"),
    "devstral": (
        "mistralai/Devstral-Small-2-24B-Instruct-2512",
        "d9ff3a2e073c5593f4d4fef4513eb067e862839f",
    ),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", required=True, type=Path)
    parser.add_argument("--task-id", default="apps-49")
    parser.add_argument("--model", choices=MODELS, default="qwen")
    parser.add_argument("--conditions", choices=("standard", "a", "b", "c"),
                        nargs="+", default=("a", "b", "c"))
    args = parser.parse_args()
    tasks = json.loads(Path("tasks/manifest.json").read_text(encoding="utf-8"))
    selected = [task for task in tasks if task["task_id"] == args.task_id]
    if len(selected) != 1:
        parser.error("Expected exactly one matching task in tasks/manifest.json.")
    task = selected[0]
    batch_id = str(uuid4())
    created_at = utc_now()
    run_ids = []
    model_id, revision = MODELS[args.model]
    for condition in args.conditions:
        run_id = str(uuid4())
        folder = args.data_dir / "runs" / run_id
        folder.mkdir(parents=True)
        request = {
            "schema_version": 1, "run_id": run_id, "batch_id": batch_id,
            "created_at": created_at, "condition": condition, "repetition": 1,
            "model_id": model_id,
            "model_revision": revision,
            "prompt_version": "standard-v1" if condition == "standard" else "agent-v1",
            "generation": {"temperature": 0, "max_output_tokens": 4096},
            "limits": {"wall_seconds": 600, "max_turns": 30, "max_total_tokens": 100000},
            **{key: task[key] for key in TASK_KEYS},
        }
        if condition == "standard":
            request["limits"].update(max_turns=None, max_total_tokens=None)
        write_result(folder / "request.json", request)
        run_ids.append(run_id)
    batches = args.data_dir / "batches"
    batches.mkdir(parents=True, exist_ok=True)
    write_result(batches / f"{batch_id}.json", {
        "schema_version": 1, "batch_id": batch_id,
        "created_at": created_at, "run_ids": run_ids,
    })
    print(f"Published {args.task_id} batch {batch_id}")


if __name__ == "__main__":
    main()

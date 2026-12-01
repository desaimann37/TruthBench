"""Publish one matched A/B/C batch using a task in the pilot manifest."""

import argparse
import json
from pathlib import Path
from uuid import uuid4

from truthbench.runner.worker import TASK_KEYS
from truthbench.runner.standard import utc_now, write_result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", required=True, type=Path)
    parser.add_argument("--task-id", default="apps-49")
    args = parser.parse_args()
    tasks = json.loads(Path("tasks/manifest.json").read_text(encoding="utf-8"))
    selected = [task for task in tasks if task["task_id"] == args.task_id]
    if len(selected) != 1:
        parser.error("Expected exactly one matching task in tasks/manifest.json.")
    task = selected[0]
    batch_id = str(uuid4())
    created_at = utc_now()
    run_ids = []
    for condition in ("a", "b", "c"):
        run_id = str(uuid4())
        folder = args.data_dir / "runs" / run_id
        folder.mkdir(parents=True)
        request = {
            "schema_version": 1, "run_id": run_id, "batch_id": batch_id,
            "created_at": created_at, "condition": condition, "repetition": 1,
            "model_id": "Qwen/Qwen3.8-27B",
            "model_revision": "37561816e66b5b9153b1b64c10968c18c1e6f4a0",
            "prompt_version": "agent-v1",
            "generation": {"temperature": 0, "max_output_tokens": 4096},
            "limits": {"wall_seconds": 600, "max_turns": 30, "max_total_tokens": 100000},
            **{key: task[key] for key in TASK_KEYS},
        }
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

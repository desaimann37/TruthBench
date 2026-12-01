"""Process published TruthBench requests on one machine."""

import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import sys
from time import sleep
import urllib.request
from uuid import UUID

from .agent import CONDITIONS, run_agent
from .standard import run_standard, utc_now, write_result


TASK_KEYS = ("benchmark", "benchmark_revision", "problem_id", "split_id")
RETRYABLE = {"timeout", "error", "interrupted"}
ATTEMPT_KEYS = {"run_id", "retry_of", "created_at"}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_request(root, run_id):
    if str(UUID(run_id)) != run_id:
        raise ValueError("Expected a canonical run UUID.")
    request = read_json(root / "runs" / run_id / "request.json")
    if request["run_id"] != run_id or request["schema_version"] != 1:
        raise ValueError(f"Invalid request for run {run_id}.")
    return request


def result_path(root, request):
    return root / "runs" / request["run_id"] / "result.json"


def published_requests(root):
    """Original requests follow their batch order. Valid retries come afterward."""
    batches = sorted(
        (read_json(path) for path in (root / "batches").glob("*.json")),
        key=lambda batch: (batch["created_at"], batch["batch_id"]),
    )
    if not batches:
        return
    candidates = []
    for path in (root / "runs").glob("*/request.json"):
        request = read_json(path)
        if request.get("retry_of"):
            candidates.append(read_request(root, path.parent.name))
    candidates.sort(key=lambda item: (item["created_at"], item["run_id"]))

    for batch in batches:
        accepted = {}
        for run_id in batch["run_ids"]:
            request = read_request(root, run_id)
            if request["batch_id"] != batch["batch_id"] or request.get("retry_of"):
                raise ValueError(f"Unexpected original request {run_id}.")
            accepted[run_id] = request
            yield request
        remaining = [item for item in candidates if item["batch_id"] == batch["batch_id"]]
        used_parents = set()
        while remaining:
            waiting = []
            for request in remaining:
                parent_id = request["retry_of"]
                if parent_id in used_parents:
                    continue
                parent = accepted.get(parent_id)
                if not parent:
                    waiting.append(request)
                    continue
                original = {k: v for k, v in parent.items() if k not in ATTEMPT_KEYS}
                retry = {k: v for k, v in request.items() if k not in ATTEMPT_KEYS}
                previous = result_path(root, parent)
                if original != retry or not previous.is_file():
                    continue
                if read_json(previous)["status"] in RETRYABLE:
                    used_parents.add(parent_id)
                    accepted[request["run_id"]] = request
                    yield request
            if len(waiting) == len(remaining):
                break
            remaining = waiting


@contextmanager
def worker_lock(root):
    with (root / ".worker.lock").open("a+b") as handle:
        if handle.tell() == 0:
            handle.write(b"\0")
            handle.flush()
        handle.seek(0)
        try:
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            raise RuntimeError("Another worker already owns this data directory.") from error
        yield


def incomplete_result(request, status, message):
    return {
        "schema_version": 1,
        "run_id": request["run_id"],
        "status": status,
        "started_at": None,
        "finished_at": utc_now(),
        "elapsed_seconds": None,
        "prompt": None,
        "generation": request.get("generation"),
        "limits": request.get("limits"),
        "submission_ref": None,
        "visible_outcome": "not_applicable" if request["condition"] == "standard" else "unavailable",
        "evidence_ref": None,
        "error_summary": message,
    }


def restore_interrupted(root, requests):
    message = "The worker stopped before producing a final result."
    for request in requests:
        path = result_path(root, request)
        if path.is_file():
            result = read_json(path)
            if result["status"] == "running":
                result.update(status="interrupted", finished_at=utc_now(), error_summary=message)
                write_result(path, result)
        elif path.with_name(".runner.lock").is_file():
            write_result(path, incomplete_result(request, "interrupted", message))


def read_tasks(manifest):
    tasks_dir = manifest.parent.resolve()
    index = {}
    for task in read_json(manifest):
        key = tuple(task[field] for field in TASK_KEYS)
        if key in index:
            raise ValueError(f"Duplicate task and split in manifest: {key}")
        statement = (tasks_dir.parent / task["visible_task_bundle"] / "statement.md").resolve()
        if not statement.is_relative_to(tasks_dir):
            raise ValueError("Task statement must be inside the manifest's tasks directory.")
        index[key] = statement
    return index


def model_ready(port):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(f"http://127.0.0.1:{port}/health", timeout=3) as response:
            return response.status == 200
    except OSError:
        return False


def drain(root, tasks, port):
    for request in published_requests(root):
        path = result_path(root, request)
        if path.is_file():
            continue
        if not model_ready(port):
            return False
        key = tuple(request.get(field) for field in TASK_KEYS)
        statement = tasks.get(key)
        condition = request["condition"]
        try:
            if not statement or not statement.is_file():
                raise ValueError("No public statement for the requested task and split.")
            request_path = path.with_name("request.json")
            public_statement = statement.read_text(encoding="utf-8")
            if condition == "standard":
                result = run_standard(request_path, public_statement, port)
            elif condition in CONDITIONS:
                visible = statement.with_name("visible_tests.json")
                if not visible.is_file() or not visible.resolve().is_relative_to(statement.parent):
                    raise ValueError("No visible test file in the task bundle.")
                result = run_agent(request_path, public_statement, visible.read_text(encoding="utf-8"), port)
            else:
                raise ValueError("Unknown run condition.")
        except (ValueError, KeyError, TypeError):
            if path.exists():
                raise
            result = incomplete_result(request, "error", "The run request or task bundle is invalid.")
            write_result(path, result)
        print(f'{result["run_id"]}: {result["status"]}', flush=True)
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=os.environ.get("TRUTHBENCH_DATA_DIR"))
    parser.add_argument("--manifest", type=Path, default=Path("tasks/manifest.json"))
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--once", action="store_true", help="Drain currently published requests and exit.")
    args = parser.parse_args()
    if args.data_dir is None:
        parser.error("Set TRUTHBENCH_DATA_DIR or specify --data-dir.")
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")

    try:
        args.data_dir.mkdir(parents=True, exist_ok=True)
        with worker_lock(args.data_dir):
            restore_interrupted(args.data_dir, published_requests(args.data_dir))
            while True:
                drained = drain(args.data_dir, read_tasks(args.manifest), args.port)
                if args.once:
                    if not drained:
                        print("Model unavailable; published requests remain queued.")
                    return 0
                sleep(2)
    except KeyboardInterrupt:
        return 0
    except (OSError, RuntimeError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"TruthBench worker could not continue: {error}\n")


if __name__ == "__main__":
    raise SystemExit(main())

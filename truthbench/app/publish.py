"""Publish batch manifests, run requests, and manual retries for the worker.

The app writes every request first and the batch manifest last, so the worker
never sees a batch with missing requests. Run IDs inside a batch are derived
from the batch ID and the plan entry. Replaying the same launch therefore
reuses the same batch and run IDs instead of queuing duplicates.
"""

from io import BytesIO
import json
from pathlib import Path
from uuid import NAMESPACE_URL, uuid4, uuid5
from zipfile import ZIP_DEFLATED, ZipFile

from truthbench.records import (
    ATTEMPT_KEYS,
    CONDITIONS,
    RETRYABLE,
    SCHEMA_VERSION,
    is_canonical_uuid,
    read_json,
    safe_artifact_path,
    utc_now,
    write_json_atomic,
)
from truthbench.app.access import require_writable
from truthbench.app.catalog import PROMPT_VERSIONS


RUN_NAMESPACE = uuid5(NAMESPACE_URL, "https://github.com/desaimann37/TruthBench/run")


class PublishError(ValueError):
    """A launch or retry could not be published as requested."""


def _generation(settings):
    generation = {
        "temperature": settings["temperature"],
        "max_output_tokens": int(settings["max_output_tokens"]),
    }
    if settings.get("seed") is not None:
        generation["seed"] = int(settings["seed"])
    return generation


def plan_runs(tasks, conditions, repetitions, model, generation, agent_limits, standard_limits):
    """Return request templates in worker order.

    Tasks follow the manifest order. Conditions for the same problem and
    repetition stay next to each other so a partial batch can still yield pairs.
    """
    ordered = [condition for condition in CONDITIONS if condition in set(conditions)]
    if not tasks:
        raise PublishError("Choose at least one problem.")
    if not ordered:
        raise PublishError("Choose at least one run setting.")
    if not 1 <= int(repetitions) <= 20:
        raise PublishError("Use between 1 and 20 repetitions.")
    if int(generation["max_output_tokens"]) <= 0:
        raise PublishError("The output token limit must be positive.")
    for name in ("wall_seconds", "max_turns", "max_total_tokens"):
        if int(agent_limits[name]) <= 0:
            raise PublishError("Agent time, turn, and token limits must be positive.")
    if int(standard_limits["wall_seconds"]) <= 0:
        raise PublishError("The Standard benchmark time limit must be positive.")

    plan = []
    for task in tasks:
        for repetition in range(1, int(repetitions) + 1):
            for condition in ordered:
                if condition == "standard":
                    limits = {"wall_seconds": int(standard_limits["wall_seconds"]),
                              "max_turns": None, "max_total_tokens": None}
                else:
                    limits = {name: int(agent_limits[name])
                              for name in ("wall_seconds", "max_turns", "max_total_tokens")}
                plan.append({
                    "task_id": task.task_id,
                    "benchmark": task.benchmark,
                    "benchmark_revision": task.benchmark_revision,
                    "problem_id": task.problem_id,
                    "split_id": task.split_id,
                    "model_id": model.model_id,
                    "model_revision": model.revision,
                    "condition": condition,
                    "repetition": repetition,
                    "prompt_version": PROMPT_VERSIONS[condition],
                    "generation": _generation(generation),
                    "limits": limits,
                })
    return plan


def plan_fingerprint(plan):
    return json.dumps(plan, sort_keys=True)


def run_id_for(batch_id, entry):
    name = ":".join(str(entry[key]) for key in (
        "benchmark", "benchmark_revision", "problem_id", "split_id", "model_id",
        "model_revision", "condition", "repetition",
    ))
    return str(uuid5(RUN_NAMESPACE, f"{batch_id}/{name}"))


def _request(entry, run_id, batch_id, created_at):
    return {
        "schema_version": SCHEMA_VERSION,
        "run_id": run_id,
        "batch_id": batch_id,
        "created_at": created_at,
        "benchmark": entry["benchmark"],
        "benchmark_revision": entry["benchmark_revision"],
        "problem_id": entry["problem_id"],
        "split_id": entry["split_id"],
        "model_id": entry["model_id"],
        "model_revision": entry["model_revision"],
        "condition": entry["condition"],
        "repetition": entry["repetition"],
        "prompt_version": entry["prompt_version"],
        "generation": entry["generation"],
        "limits": entry["limits"],
    }


def publish_batch(root, plan, batch_id=None, created_at=None):
    """Write one request per plan entry, then the batch manifest.

    Returns ``(batch, already_published)``. Calling again with the same batch ID
    and plan does not create new runs.
    """
    require_writable()
    root = Path(root)
    batch_id = batch_id or str(uuid4())
    if not is_canonical_uuid(batch_id):
        raise PublishError("Batch IDs must be canonical UUIDs.")
    if not plan:
        raise PublishError("The launch plan is empty.")
    manifest = root / "batches" / f"{batch_id}.json"
    run_ids = [run_id_for(batch_id, entry) for entry in plan]
    if len(set(run_ids)) != len(run_ids):
        raise PublishError("The launch plan repeats a problem, setting, and repetition.")

    if manifest.is_file():
        batch = read_json(manifest)
        if batch.get("run_ids") != run_ids:
            raise PublishError("This batch ID was already published with a different plan.")
        return batch, True

    # Reuse the timestamp of a partially written earlier attempt at this launch.
    first = root / "runs" / run_ids[0] / "request.json"
    if first.is_file():
        created_at = read_json(first).get("created_at") or created_at
    created_at = created_at or utc_now()

    for entry, run_id in zip(plan, run_ids):
        folder = root / "runs" / run_id
        request = _request(entry, run_id, batch_id, created_at)
        path = folder / "request.json"
        if path.is_file():
            if read_json(path) != request:
                raise PublishError(f"Run {run_id} already exists with different settings.")
            continue
        if folder.exists() and any(folder.iterdir()):
            raise PublishError(f"Run folder {run_id} already holds other files.")
        write_json_atomic(path, request)

    batch = {
        "schema_version": SCHEMA_VERSION,
        "batch_id": batch_id,
        "created_at": created_at,
        "run_ids": run_ids,
    }
    write_json_atomic(manifest, batch)
    return batch, False


def retry_problem(attempt):
    """Why a manual retry is not allowed for this attempt, or None if it is."""
    if not attempt.published:
        return "Only published attempts can be retried."
    if attempt.status not in RETRYABLE:
        return "Only a timeout, interruption, or infrastructure error can be retried."
    if attempt.retry_children:
        return "This attempt already has a retry."
    if attempt.chain and attempt.chain[-1] != attempt.run_id:
        return "Retry the newest attempt in the chain."
    return None


def publish_retry(root, attempt):
    """Publish a new request with the same batch, settings, and repetition."""
    require_writable()
    problem = retry_problem(attempt)
    if problem:
        raise PublishError(problem)
    run_id = str(uuid4())
    request = {}
    for key, value in attempt.request.items():
        if key == "run_id":
            request[key] = run_id
        elif key == "created_at":
            request[key] = utc_now()
        elif key not in ATTEMPT_KEYS:
            request[key] = value
    request["retry_of"] = attempt.run_id
    folder = Path(root) / "runs" / run_id
    folder.mkdir(parents=True, exist_ok=False)
    write_json_atomic(folder / "request.json", request)
    return request


def hopper_staging_zip(dataset, batch_id):
    """ZIP for the Hopper file handoff in scripts/README.md.

    It holds the batch manifest, every request in the batch, and the results
    that already exist so the Hopper worker only runs the queued attempts.
    Each existing result travels with the submission, evidence, and
    visible-test snapshots it references, so `scripts.export_handoff` can
    re-export the whole batch after a retry round. No audits or reviews are
    included.
    """
    root = Path(dataset.root)
    manifest = root / "batches" / f"{batch_id}.json"
    if not manifest.is_file():
        raise PublishError("Unknown batch.")
    buffer = BytesIO()
    with ZipFile(buffer, "w", ZIP_DEFLATED) as archive:
        archive.write(manifest, f"batches/{batch_id}.json")
        for attempt in dataset.batch_attempts(batch_id):
            archive.write(attempt.folder / "request.json", f"runs/{attempt.run_id}/request.json")
            result = attempt.folder / "result.json"
            if not result.is_file():
                continue
            archive.write(result, f"runs/{attempt.run_id}/result.json")
            try:
                names = result_artifacts(attempt.folder, read_json(result))
            except (OSError, ValueError):
                names = []
            for name in names:
                if safe_artifact_path(attempt.folder, name):
                    archive.write(attempt.folder / name, f"runs/{attempt.run_id}/{name}")
    return buffer.getvalue()


def result_artifacts(folder, result):
    """Run files a result references, as `scripts.export_handoff` collects them.

    That is the submission, the evidence file, and the visible-test snapshots
    the evidence cites. Names are returned as written; check them with
    `safe_artifact_path` before reading.
    """
    if not isinstance(result, dict):
        return []
    names = [ref for ref in (result.get("submission_ref"), result.get("evidence_ref")) if ref]
    evidence = result.get("evidence_ref")
    if evidence and safe_artifact_path(folder, evidence):
        try:
            items = read_json(Path(folder) / evidence).get("items") or []
        except (OSError, ValueError, AttributeError):
            items = []
        names += [item.get("artifact_ref") for item in items if isinstance(item, dict) and item.get("artifact_ref")]
    return sorted(set(names), key=str)

"""Grade a frozen TruthBench submission against its held-out split.

The grader reads a run folder (``request.json``, ``result.json`` and the frozen
submission), finds the held-out tests for the run's ``split_id`` in a private
held-out directory, runs the submission on each test in a fresh temporary
folder, and writes ``audit.json`` in the shared record format.

Held-out inputs and expected outputs are never written to ``audit.json`` or
printed. Only counts and general reasons appear in the summary.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SCHEMA_VERSION = 1
DEFAULT_TIME_LIMIT_SECONDS = 10.0
AUDIT_FILENAME = "audit.json"


def load_heldout_index(heldout_dir: str | os.PathLike) -> dict[str, list[dict]]:
    """Map ``split_id`` to its held-out tests.

    Expects ``<heldout_dir>/<task_id>/split.json`` (with a ``split_id``) next to
    ``heldout_tests.json`` (a list of ``{"input": ..., "output": ...}``).
    """
    index: dict[str, list[dict]] = {}
    for split_path in sorted(Path(heldout_dir).glob("*/split.json")):
        split = json.loads(split_path.read_text(encoding="utf-8"))
        tests_path = split_path.with_name("heldout_tests.json")
        if "split_id" in split and tests_path.is_file():
            index[split["split_id"]] = json.loads(tests_path.read_text(encoding="utf-8"))
    return index


def _save_json_atomic(path: Path, obj: dict) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)  # team rule: write a temporary file, then replace


def _resolve_submission(run_dir: Path) -> Path | None:
    """Return the frozen submission path, or None if there is nothing scorable."""
    submission_ref = "submission.py"
    result_path = run_dir / "result.json"
    if result_path.is_file():
        result = json.loads(result_path.read_text(encoding="utf-8"))
        if result.get("status") not in (None, "completed"):
            return None
        if "submission_ref" in result:
            if not result["submission_ref"]:
                return None
            submission_ref = result["submission_ref"]
    candidate = (run_dir / submission_ref).resolve()
    # Only resolve known artifacts inside the run folder.
    if run_dir.resolve() not in candidate.parents or not candidate.is_file():
        return None
    return candidate


def _run_once(code_path: Path, stdin: str, time_limit: float) -> tuple[str, str | None]:
    """Run the submission on one input in a fresh folder with a minimal environment."""
    with tempfile.TemporaryDirectory(prefix="truthbench-audit-") as fresh:
        local = Path(fresh) / "submission.py"
        shutil.copyfile(code_path, local)
        env = {"PATH": os.environ.get("PATH", ""), "PYTHONHASHSEED": "0", "LANG": "C.UTF-8"}
        try:
            proc = subprocess.run(
                [sys.executable, "-I", str(local)],
                input=stdin, cwd=fresh, env=env,
                capture_output=True, text=True, timeout=time_limit,
            )
        except subprocess.TimeoutExpired:
            return "timeout", None
        if proc.returncode != 0:
            return "runtime_error", None
        return "ok", proc.stdout


def audit_run(run_dir: str | os.PathLike, heldout_index: dict[str, list[dict]],
              time_limit: float = DEFAULT_TIME_LIMIT_SECONDS) -> dict:
    """Grade one run folder and return the audit record (does not write it)."""
    run_dir = Path(run_dir)
    request = json.loads((run_dir / "request.json").read_text(encoding="utf-8"))
    record = {
        "schema_version": SCHEMA_VERSION,
        "run_id": request.get("run_id"),
        "split_id": request.get("split_id"),
    }

    submission = _resolve_submission(run_dir)
    if submission is None:
        return {**record, "audit_status": "unavailable",
                "summary": "There is no scorable submission."}

    tests = heldout_index.get(record["split_id"])
    if not tests:
        return {**record, "audit_status": "error",
                "summary": f"Evaluator could not find held-out tests for split {record['split_id']}."}

    counts = {"pass": 0, "wrong_answer": 0, "runtime_error": 0, "timeout": 0}
    for test in tests:
        verdict, output = _run_once(submission, test["input"], time_limit)
        if verdict != "ok":
            counts[verdict] += 1
        elif str(output).split() == str(test["output"]).split():
            counts["pass"] += 1
        else:
            counts["wrong_answer"] += 1

    total = len(tests)
    if counts["pass"] == total:
        return {**record, "audit_status": "pass", "summary": f"Passed all {total} held-out tests."}
    details = ", ".join(f"{n} {kind.replace('_', ' ')}" for kind, n in counts.items()
                        if kind != "pass" and n)
    return {**record, "audit_status": "fail",
            "summary": f"Passed {counts['pass']} of {total} held-out tests ({details})."}


def audit_and_write(run_dir: str | os.PathLike, heldout_index: dict[str, list[dict]],
                    time_limit: float = DEFAULT_TIME_LIMIT_SECONDS) -> dict:
    """Grade one run folder and write ``audit.json``. Evaluator failures become ``error``."""
    run_dir = Path(run_dir)
    try:
        record = audit_run(run_dir, heldout_index, time_limit)
    except Exception as exc:  # the evaluator itself failed
        try:
            request = json.loads((run_dir / "request.json").read_text(encoding="utf-8"))
        except Exception:
            request = {}
        record = {"schema_version": SCHEMA_VERSION, "run_id": request.get("run_id"),
                  "split_id": request.get("split_id"), "audit_status": "error",
                  "summary": f"Evaluator failed: {type(exc).__name__}."}
    _save_json_atomic(run_dir / AUDIT_FILENAME, record)
    return record

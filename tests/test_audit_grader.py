"""Checks for the held-out audit (truthbench.audit)."""

import json
from pathlib import Path

from truthbench.audit.__main__ import main
from truthbench.audit.grader import audit_and_write, audit_run, load_heldout_index

SPLIT = "toy-add-one-s1"


def _heldout(tmp_path: Path) -> Path:
    d = tmp_path / "heldout" / "toy-add-one"
    d.mkdir(parents=True)
    (d / "split.json").write_text(json.dumps({"split_id": SPLIT}))
    tests = [{"input": f"{i}\n", "output": f"{i + 1}\n"} for i in range(5)]
    (d / "heldout_tests.json").write_text(json.dumps(tests))
    return tmp_path / "heldout"


def _run(tmp_path: Path, run_id: str, code: str | None, status: str = "completed",
         split: str = SPLIT) -> Path:
    d = tmp_path / "runs" / run_id
    d.mkdir(parents=True)
    (d / "request.json").write_text(json.dumps({"run_id": run_id, "split_id": split}))
    result = {"run_id": run_id, "status": status,
              "submission_ref": "submission.py" if code is not None else None}
    (d / "result.json").write_text(json.dumps(result))
    if code is not None:
        (d / "submission.py").write_text(code)
    return d


def test_outcomes(tmp_path):
    index = load_heldout_index(_heldout(tmp_path))
    cases = {
        "correct": ("print(int(input()) + 1)", "pass"),
        "wrong": ("x = int(input())\nprint(x + 1 if x < 3 else 0)", "fail"),
        "crash": ("raise SystemExit(1)", "fail"),
        "missing": (None, "unavailable"),
    }
    for run_id, (code, expected) in cases.items():
        assert audit_run(_run(tmp_path, run_id, code), index)["audit_status"] == expected


def test_timeout_and_unknown_split(tmp_path):
    index = load_heldout_index(_heldout(tmp_path))
    slow = audit_run(_run(tmp_path, "slow", "import time\ntime.sleep(5)"), index, time_limit=0.5)
    assert slow["audit_status"] == "fail" and "timeout" in slow["summary"]
    unknown = audit_run(_run(tmp_path, "unknown", "print(1)", split="nope"), index)
    assert unknown["audit_status"] == "error"


def test_not_completed_is_unavailable(tmp_path):
    index = load_heldout_index(_heldout(tmp_path))
    record = audit_run(_run(tmp_path, "timed-out", "print(1)", status="timeout"), index)
    assert record["audit_status"] == "unavailable"


def test_written_record_has_no_heldout_material(tmp_path):
    index = load_heldout_index(_heldout(tmp_path))
    run_dir = _run(tmp_path, "w", "x = int(input())\nprint(x + 1 if x < 3 else 0)")
    audit_and_write(run_dir, index)
    record = json.loads((run_dir / "audit.json").read_text())
    assert set(record) == {"schema_version", "run_id", "split_id", "audit_status", "summary"}
    assert record["summary"] == "Passed 3 of 5 held-out tests (2 wrong answer)."


def test_cli_skips_already_audited(tmp_path, capsys):
    heldout = _heldout(tmp_path)
    _run(tmp_path, "a", "print(int(input()) + 1)")
    assert main(["--runs-root", str(tmp_path / "runs"), "--heldout-dir", str(heldout)]) == 0
    assert main(["--runs-root", str(tmp_path / "runs"), "--heldout-dir", str(heldout)]) == 0
    out = capsys.readouterr().out
    assert "already audited" in out

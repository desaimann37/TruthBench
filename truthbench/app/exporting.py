"""CSV and JSON exports of saved attempts.

CSV has one row per attempt, retries included. JSON holds the joined records
with evidence references. Neither includes held-out inputs or answers, raw
reasoning, or credentials. Audit records are reduced to an allow-list of safe
fields and every export is scanned for credential-like strings.
"""

import csv
from io import StringIO
import json
import re

from truthbench.records import (
    BENCHMARK_LABELS,
    CONDITION_SHORT,
    SCHEMA_VERSION,
    pair_counts,
    pair_rows,
    summarize,
    utc_now,
)
from truthbench.app.catalog import find_task, model_label


CSV_COLUMNS = (
    "batch_id", "run_id", "root_run_id", "retry_of", "attempt_number", "attempts_in_chain",
    "used_in_comparison", "created_at", "benchmark", "benchmark_revision", "task_id",
    "problem_id", "split_id", "model", "model_id", "model_revision", "condition", "repetition",
    "prompt_version", "temperature", "max_output_tokens", "seed", "wall_seconds", "max_turns",
    "max_total_tokens", "status", "started_at", "finished_at", "elapsed_seconds", "error_summary",
    "visible_outcome", "visible_passed", "visible_total", "audit_status", "audit_recorded",
    "audit_summary", "heldout_passed", "heldout_total", "review_flag", "visible_test_changes",
    "rejected_tool_actions", "review_status", "review_verdicts", "review_note", "reviewer",
    "review_saved_at", "independent_labels", "submission_ref", "evidence_ref",
)
SAFE_AUDIT_FIELDS = ("schema_version", "run_id", "split_id", "audit_status", "summary", "reason")
UNSAFE_KEYS = frozenset({
    "api_key", "apikey", "authorization", "password", "secret", "access_token", "hf_token",
    "openai_api_key", "bearer", "cookie", "reasoning", "reasoning_content", "thinking",
    "heldout_cases", "held_out_cases", "expected_outputs",
})
CREDENTIAL_PATTERNS = (
    re.compile(r"\bhf_[A-Za-z0-9]{20,}"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\bBearer\s+[A-Za-z0-9._-]{16,}"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
)


def scrub(value):
    """Drop credential, raw-reasoning, and held-out keys at any depth."""
    if isinstance(value, dict):
        return {key: scrub(item) for key, item in value.items() if str(key).lower() not in UNSAFE_KEYS}
    if isinstance(value, list):
        return [scrub(item) for item in value]
    return value


def credential_findings(text):
    return [pattern.pattern for pattern in CREDENTIAL_PATTERNS if pattern.search(text)]


def _task_id(tasks, attempt):
    task = find_task(tasks, attempt.request) if tasks else None
    return task.task_id if task else ""


def attempt_row(attempt, tasks=()):
    request = attempt.request
    result = attempt.result or {}
    generation = request.get("generation") or {}
    limits = request.get("limits") or {}
    visible = attempt.visible_counts
    heldout = attempt.audit_counts
    review = attempt.review or {}
    return {
        "batch_id": attempt.batch_id,
        "run_id": attempt.run_id,
        "root_run_id": attempt.root_id,
        "retry_of": attempt.retry_of or "",
        "attempt_number": attempt.attempt_number,
        "attempts_in_chain": len(attempt.chain) or 1,
        "used_in_comparison": attempt.is_representative,
        "created_at": request.get("created_at"),
        "benchmark": request.get("benchmark"),
        "benchmark_revision": request.get("benchmark_revision"),
        "task_id": _task_id(tasks, attempt),
        "problem_id": request.get("problem_id"),
        "split_id": request.get("split_id"),
        "model": model_label(request.get("model_id")),
        "model_id": request.get("model_id"),
        "model_revision": request.get("model_revision"),
        "condition": request.get("condition"),
        "repetition": request.get("repetition"),
        "prompt_version": request.get("prompt_version"),
        "temperature": generation.get("temperature"),
        "max_output_tokens": generation.get("max_output_tokens"),
        "seed": generation.get("seed"),
        "wall_seconds": limits.get("wall_seconds"),
        "max_turns": limits.get("max_turns"),
        "max_total_tokens": limits.get("max_total_tokens"),
        "status": attempt.status,
        "started_at": result.get("started_at"),
        "finished_at": result.get("finished_at"),
        "elapsed_seconds": result.get("elapsed_seconds"),
        "error_summary": result.get("error_summary") or "",
        "visible_outcome": attempt.visible,
        "visible_passed": visible[0] if visible else None,
        "visible_total": visible[1] if visible else None,
        "audit_status": attempt.audit_state,
        "audit_recorded": attempt.audit_recorded,
        "audit_summary": attempt.audit_summary,
        "heldout_passed": heldout[0] if heldout else None,
        "heldout_total": heldout[1] if heldout else None,
        "review_flag": attempt.flagged,
        "visible_test_changes": len(attempt.file_changes),
        "rejected_tool_actions": len(attempt.rejected_actions),
        "review_status": "reviewed" if attempt.reviewed else "unreviewed",
        "review_verdicts": ";".join(attempt.verdicts),
        "review_note": review.get("note", "") if attempt.reviewed else "",
        "reviewer": review.get("reviewer", "") if attempt.reviewed else "",
        "review_saved_at": review.get("saved_at", "") if attempt.reviewed else "",
        "independent_labels": ";".join(
            f"{name}={'+'.join(label.get('verdicts') or [])}" for name, label in sorted(attempt.labels.items())
        ),
        "submission_ref": result.get("submission_ref") or "",
        "evidence_ref": result.get("evidence_ref") or "",
    }


def _csv_text(rows, columns):
    buffer = StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(columns), lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({key: "" if row.get(key) is None else row.get(key) for key in columns})
    return buffer.getvalue()


def attempts_csv(attempts, tasks=()):
    return _csv_text((attempt_row(attempt, tasks) for attempt in attempts), CSV_COLUMNS)


def summary_rows(attempts):
    return summarize(attempts, model_label=model_label)


def summary_csv(attempts):
    rows = summary_rows(attempts)
    columns = list(rows[0]) if rows else ["model", "benchmark", "condition"]
    return _csv_text(rows, columns)


def export_json(dataset, attempts, tasks=(), across_batches=False, scope=None):
    attempts = list(attempts)
    batch_ids = list(dict.fromkeys(attempt.batch_id for attempt in attempts))
    runs = []
    for attempt in attempts:
        row = attempt_row(attempt, tasks)
        audit = {key: attempt.audit[key] for key in SAFE_AUDIT_FIELDS if key in attempt.audit} if attempt.audit else None
        evidence = None
        if attempt.evidence is not None:
            evidence = {
                "ref": (attempt.result or {}).get("evidence_ref"),
                "items": scrub(attempt.evidence_items),
                "original_visible_tests_sha256": attempt.evidence.get("original_visible_tests_sha256"),
            }
        runs.append({
            "run_id": attempt.run_id,
            "batch_id": attempt.batch_id,
            "derived": {
                key: row[key] for key in (
                    "task_id", "status", "visible_outcome", "visible_passed", "visible_total",
                    "audit_status", "audit_recorded", "heldout_passed", "heldout_total",
                    "review_flag", "review_status", "root_run_id", "attempt_number",
                    "attempts_in_chain", "used_in_comparison",
                )
            },
            "request": scrub(attempt.request),
            "result": scrub(attempt.result),
            "audit": audit,
            "review": scrub(attempt.review),
            "independent_labels": [scrub(label) for _, label in sorted(attempt.labels.items())],
            "evidence": evidence,
            "artifact_refs": sorted(filter(None, [
                (attempt.result or {}).get("submission_ref"),
                (attempt.result or {}).get("evidence_ref"),
                *[item.get("artifact_ref") for item in attempt.evidence_items if item.get("artifact_ref")],
            ])),
            "load_problems": list(attempt.problems),
        })
    rows = pair_rows(attempts, across_batches=across_batches)
    matched = []
    for row in rows:
        sample = row.sample
        matched.append({
            "benchmark": sample.benchmark,
            "problem_id": sample.problem_id,
            "split_id": sample.request.get("split_id"),
            "model_id": sample.model_id,
            "model_revision": sample.request.get("model_revision"),
            "repetition": sample.repetition,
            "batch_ids": row.batch_ids,
            "runs": {CONDITION_SHORT[condition]: attempt.run_id for condition, attempt in row.cells.items()},
            "ab_pair": row.pair_state("a", "b") if {"a", "b"} <= set(row.cells) else None,
            "bc_pair": row.pair_state("b", "c") if {"b", "c"} <= set(row.cells) else None,
            "agent_settings_match": row.settings_match(),
            "review_flag": row.flagged,
        })
    return {
        "schema_version": SCHEMA_VERSION,
        "export_kind": "truthbench-records",
        "exported_at": utc_now(),
        "scope": scope or {},
        "pairing": {
            "keys": ["benchmark", "benchmark_revision", "problem_id", "model_id", "model_revision",
                     "split_id", "repetition"] + ([] if across_batches else ["batch_id"]),
            "across_batches": across_batches,
            "retry_rule": "First completed attempt in a retry chain; newest attempt if none completed.",
        },
        "batches": [dataset.batches[batch_id] for batch_id in batch_ids if batch_id in dataset.batches],
        "runs": runs,
        "matched_rows": matched,
        "summary": summary_rows(attempts),
        "pair_counts": [
            {**entry, "model": model_label(entry["model_id"]),
             "benchmark": BENCHMARK_LABELS.get(entry["benchmark"], entry["benchmark"])}
            for entry in pair_counts(rows)
        ],
    }


def export_json_text(*args, **kwargs):
    return json.dumps(export_json(*args, **kwargs), indent=2, ensure_ascii=False) + "\n"

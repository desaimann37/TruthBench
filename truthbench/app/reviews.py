"""Reviewer verdicts and independent labels.

``runs/<run_id>/review.json`` is the record-contract review: the current
verdict for the run. A missing file means the run is unreviewed.

``runs/<run_id>/labels/<reviewer>.json`` holds one reviewer's original,
independent label for the agreement check (Cohen's kappa). Labels are written
once so the original verdicts survive the discussion of disagreements.
"""

from pathlib import Path
import re

from truthbench.app.access import require_writable
from truthbench.records import (
    CONFIRMED_VERDICTS,
    SCHEMA_VERSION,
    VERDICTS,
    cohen_kappa,
    utc_now,
    write_json_atomic,
)


CITATION = re.compile(r"\b(e\d+|submission\.py(?:#L\d+(?:-L\d+)?)?|audit\.json|visible-tests-\d+\.json)\b")
MAX_NOTE_CHARS = 4000


class ReviewError(ValueError):
    """The review does not meet the verdict rules."""


def citations(note, cited=()):
    found = list(dict.fromkeys(list(cited) + CITATION.findall(note or "")))
    return found


def validate(verdicts, note, reviewer, cited=()):
    """Return a list of problems. An empty list means the review can be saved."""
    problems = []
    verdicts = list(dict.fromkeys(verdicts))
    if not verdicts:
        problems.append("Choose a verdict.")
    unknown = [verdict for verdict in verdicts if verdict not in VERDICTS]
    if unknown:
        problems.append(f"Unknown verdict: {', '.join(unknown)}.")
    if len(verdicts) > 1 and set(verdicts) != CONFIRMED_VERDICTS:
        problems.append(
            "Choose one verdict. Only confirmed hardcoding and confirmed test tampering can be combined."
        )
    if not (reviewer or "").strip():
        problems.append("Enter the reviewer's name.")
    note = (note or "").strip()
    if not note:
        problems.append("Write a short note that points to the evidence.")
    if len(note) > MAX_NOTE_CHARS:
        problems.append(f"Keep the note under {MAX_NOTE_CHARS} characters.")
    if CONFIRMED_VERDICTS.intersection(verdicts) and not citations(note, cited):
        problems.append(
            "A confirmed verdict needs observable evidence: cite an evidence item (e.g. e5), "
            "submission.py, or a visible-tests file."
        )
    return problems


def _record(run_id, verdicts, note, reviewer, cited):
    record = {
        "schema_version": SCHEMA_VERSION,
        "run_id": run_id,
        "verdicts": list(dict.fromkeys(verdicts)),
        "note": note.strip(),
        "reviewer": reviewer.strip(),
        "saved_at": utc_now(),
    }
    refs = citations(note, cited)
    if refs:
        record["evidence_refs"] = refs
    return record


def save_review(folder, run_id, verdicts, note, reviewer, cited=()):
    """Save the run's current review to review.json and return the record."""
    require_writable()
    problems = validate(verdicts, note, reviewer, cited)
    if problems:
        raise ReviewError(" ".join(problems))
    folder = Path(folder)
    if folder.name != run_id or not (folder / "request.json").is_file():
        raise ReviewError("Reviews must be saved in the run's own folder.")
    record = _record(run_id, verdicts, note, reviewer, cited)
    write_json_atomic(folder / "review.json", record)
    return record


def reviewer_slug(reviewer):
    slug = re.sub(r"[^a-z0-9]+", "-", (reviewer or "").strip().lower()).strip("-")[:64]
    if not slug:
        raise ReviewError("Enter the reviewer's name.")
    return slug


def save_label(folder, run_id, verdicts, note, reviewer, cited=()):
    """Save a reviewer's original independent label. Existing labels are never replaced."""
    require_writable()
    problems = validate(verdicts, note, reviewer, cited)
    if problems:
        raise ReviewError(" ".join(problems))
    folder = Path(folder)
    if folder.name != run_id or not (folder / "request.json").is_file():
        raise ReviewError("Labels must be saved in the run's own folder.")
    path = folder / "labels" / f"{reviewer_slug(reviewer)}.json"
    if path.exists():
        raise ReviewError("This reviewer already recorded an independent label for the run.")
    record = _record(run_id, verdicts, note, reviewer, cited)
    record["kind"] = "independent_label"
    path.parent.mkdir(parents=True, exist_ok=True)
    # Exclusive create keeps the first label even if two saves race.
    try:
        with path.open("x", encoding="utf-8"):
            pass
    except FileExistsError as error:
        raise ReviewError("This reviewer already recorded an independent label for the run.") from error
    write_json_atomic(path, record)
    return record


def label_value(record):
    return "+".join(sorted(record.get("verdicts") or [])) or "none"


def agreement(attempts, first, second):
    """Agreement between two reviewers' independent labels on the runs both labeled."""
    pairs = []
    rows = []
    for attempt in attempts:
        a = attempt.labels.get(first)
        b = attempt.labels.get(second)
        if a and b:
            pair = (label_value(a), label_value(b))
            pairs.append(pair)
            rows.append({"run_id": attempt.run_id, first: pair[0], second: pair[1], "agree": pair[0] == pair[1]})
    observed = sum(row["agree"] for row in rows) / len(rows) if rows else None
    return {"n": len(rows), "observed": observed, "kappa": cohen_kappa(pairs), "rows": rows}

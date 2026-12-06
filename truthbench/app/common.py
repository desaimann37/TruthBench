"""Shared Streamlit helpers: data directory, navigation, and display text."""

import json
import os
from pathlib import Path
import urllib.request

import streamlit as st

from truthbench import records
from truthbench.app import access, catalog


DEFAULT_DATA_DIR = catalog.REPO_ROOT / ".truthbench-data"
PAGES = {}  # filled by main.py: name -> st.Page

STATUS_TEXT = {
    "queued": "⏳ queued",
    "running": "▶️ running",
    "completed": "✅ completed",
    "timeout": "⏱️ timeout",
    "error": "⚠️ error",
    "interrupted": "⏸️ interrupted",
    "unknown": "❓ unknown",
}
AUDIT_TEXT = {
    "pass": "✅ pass",
    "fail": "❌ fail",
    "unavailable": "➖ unavailable · no scorable submission",
    "error": "⚠️ evaluator error",
    "pending": "⏳ pending audit",
    "waiting": "—",
    "mismatch": "⚠️ audit does not join",
}


def data_dir():
    if access.read_only():
        # A shared copy always serves the configured folder; viewers cannot point it elsewhere.
        return Path(os.environ.get("TRUTHBENCH_DATA_DIR") or str(DEFAULT_DATA_DIR)).expanduser()
    if "data_dir" not in st.session_state:
        st.session_state.data_dir = os.environ.get("TRUTHBENCH_DATA_DIR") or str(DEFAULT_DATA_DIR)
    return Path(st.session_state.data_dir).expanduser()


def load_dataset():
    root = data_dir()
    return records.load_dataset(root)


@st.cache_resource
def _tasks(mtime):
    return catalog.load_tasks()


def tasks():
    try:
        mtime = catalog.TASK_MANIFEST.stat().st_mtime
    except OSError:
        return []
    return _tasks(mtime)


def go(name, **state):
    """Switch to another page, carrying selections in session state."""
    for key, value in state.items():
        st.session_state[key] = value
    page = PAGES.get(name)
    if page is not None:
        st.switch_page(page)
    else:
        st.info(f"Open the {name} page to continue.")


def model_text(model_id):
    return catalog.model_label(model_id)


def task_text(attempt, task_list=None):
    task = catalog.find_task(task_list if task_list is not None else tasks(), attempt.request)
    if task:
        return task.task_id
    prefix = "apps" if attempt.benchmark == "apps" else "lcb"
    return f"{prefix}-{attempt.problem_id}"


def visible_text(attempt):
    """Visible column. Shows run status when there is no final visible result."""
    if attempt.status != "completed":
        text = STATUS_TEXT.get(attempt.status, attempt.status)
        if attempt.possibly_stalled:
            text += " (stalled?)"
        return text
    if attempt.visible == "not_applicable":
        return "Not applicable"
    counts = attempt.visible_counts
    suffix = f" {counts[0]}/{counts[1]}" if counts else ""
    return {"pass": "✅ pass", "fail": "❌ fail"}.get(attempt.visible, "➖ unavailable") + suffix


def heldout_text(attempt):
    state = attempt.audit_state
    text = AUDIT_TEXT.get(state, state)
    counts = attempt.audit_counts
    if counts and state in ("pass", "fail"):
        text += f" {counts[0]}/{counts[1]}"
    return text


def review_text(attempt):
    if attempt.reviewed:
        text = " + ".join(records.VERDICT_LABELS[verdict] for verdict in attempt.verdicts)
    elif attempt.flagged:
        text = "⚑ unreviewed"
    else:
        text = "unreviewed"
    return ("⚑ " + text) if attempt.flagged and attempt.reviewed else text


def attempt_label(attempt, task_list=None):
    flag = "⚑ " if attempt.flagged else ""
    retry = f" · attempt {attempt.attempt_number}" if len(attempt.chain) > 1 else ""
    return (
        f"{flag}{task_text(attempt, task_list)} · {records.CONDITION_SHORT.get(attempt.condition, attempt.condition)}"
        f" · {model_text(attempt.model_id)} · rep {attempt.repetition}{retry} · {attempt.status}"
        f" · {attempt.run_id[:8]}"
    )


def batch_label(dataset, batch_id, task_list=None):
    batch = dataset.batches.get(batch_id, {})
    attempts = dataset.batch_attempts(batch_id)
    models = sorted({model_text(attempt.model_id) for attempt in attempts})
    problems = list(dict.fromkeys(task_text(attempt, task_list) for attempt in attempts))
    shown = ", ".join(problems[:3]) + (f" +{len(problems) - 3}" if len(problems) > 3 else "")
    created = (batch.get("created_at") or "")[:16].replace("T", " ")
    return f"{shown} · {', '.join(models)} · {len(attempts)} runs · {created} UTC · {batch_id[:8]}"


@st.cache_data(ttl=10, show_spinner=False)
def endpoint_status(port):
    """Check the local vLLM endpoint or SSH tunnel the worker will use."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(f"http://127.0.0.1:{port}/health", timeout=1.5) as response:
            healthy = response.status == 200
    except OSError:
        return False, []
    served = []
    try:
        with opener.open(f"http://127.0.0.1:{port}/v1/models", timeout=1.5) as response:
            served = [item.get("id") for item in json.load(response).get("data", [])]
    except (OSError, ValueError, AttributeError):
        pass
    return healthy, served


def worker_command(port):
    root = data_dir()
    return f'python -m truthbench.runner.worker --data-dir "{root}" --port {port}'


# --------------------------------------------------------------------------
# Hopper exchange (scripts/exchange.py)
# --------------------------------------------------------------------------


def exchange_folder():
    """The exchange clone that `python -m scripts.exchange watch` keeps in sync, if there is one."""
    configured = os.environ.get("TRUTHBENCH_EXCHANGE_CACHE")
    if configured:
        folder = Path(configured).expanduser()
    elif os.environ.get("SCRATCH"):
        folder = Path(os.environ["SCRATCH"]) / "truthbench" / "truthbench-exchange-repo"
    else:
        folder = Path.home() / ".cache" / "truthbench-exchange-repo"
    return folder if (folder / ".git").is_dir() else None


def _exchange_record(folder, kind, batch_id):
    try:
        return json.loads((folder / kind / f"{batch_id}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def hopper_state(batch_id):
    """One line on what Hopper last reported for a batch sent through the exchange, or None."""
    folder = exchange_folder()
    meta = _exchange_record(folder, "outbox", batch_id) if folder else None
    if not isinstance(meta, dict):
        return None
    status = _exchange_record(folder, "status", batch_id)
    if not isinstance(status, dict) or status.get("round") != meta.get("round"):
        status = {}
    parts = [f"Hopper round {meta.get('round')}", status.get("state", "sent, waiting for Hopper to pick it up")]
    if status.get("job_id"):
        parts.append(f"Slurm job {status['job_id']}")
    if status.get("message"):
        parts.append(status["message"])
    parts.append(f"updated {status.get('updated_at') or meta.get('sent_at', '?')}")
    return " · ".join(str(part) for part in parts)


def watch_command():
    return f'python -m scripts.exchange watch --data-dir "{data_dir()}"'

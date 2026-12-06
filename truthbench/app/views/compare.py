"""Compare results: matched rows by problem and repetition, every attempt, and summary counts."""

import re

import pandas as pd
import streamlit as st

from truthbench import records
from truthbench.app import access, common, exporting


VIEWS = {
    "All settings": records.CONDITIONS,
    "A/B · file permissions": ("a", "b"),
    "B/C · warning": ("b", "c"),
    "Standard benchmark only": ("standard",),
}
SAVED_DIR = "comparisons"


# --------------------------------------------------------------------------
# Saved comparisons
# --------------------------------------------------------------------------


def _saved(root):
    folder = root / SAVED_DIR
    saved = {}
    for path in sorted(folder.glob("*.json")) if folder.is_dir() else []:
        try:
            record = records.read_json(path)
        except (OSError, ValueError):
            continue
        if isinstance(record, dict) and record.get("name"):
            saved[path.stem] = record
    return saved


def _apply_saved(root):
    choice = st.session_state.get("cmp_saved_choice")
    record = _saved(root).get(choice)
    if not record:
        return
    st.session_state.cmp_batches = [batch for batch in record.get("batch_ids", [])]
    st.session_state.cmp_view = record.get("view", "All settings")
    st.session_state.cmp_across = bool(record.get("across_batches"))
    st.session_state.cmp_flagged = False
    st.session_state.cmp_incomplete = False


def _save_current(root, name):
    access.require_writable()
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:60]
    if not slug:
        raise ValueError("Enter a name for the comparison.")
    record = {
        "schema_version": records.SCHEMA_VERSION,
        "name": name.strip(),
        "saved_at": records.utc_now(),
        "batch_ids": list(st.session_state.get("cmp_batches", [])),
        "view": st.session_state.get("cmp_view", "All settings"),
        "across_batches": bool(st.session_state.get("cmp_across")),
    }
    records.write_json_atomic(root / SAVED_DIR / f"{slug}.json", record)
    return slug


# --------------------------------------------------------------------------
# Tables
# --------------------------------------------------------------------------


def _matched_frame(rows, conditions, task_list):
    data = []
    for row in rows:
        sample = row.sample
        entry = {
            "Problem": common.task_text(sample, task_list),
            "Benchmark": records.BENCHMARK_LABELS.get(sample.benchmark, sample.benchmark),
            "Model": common.model_text(sample.model_id),
            "Rep": sample.repetition,
        }
        for condition in conditions:
            short = records.CONDITION_SHORT[condition]
            attempt = row.cells.get(condition)
            if attempt is None:
                entry[f"{short} visible"] = "— not requested"
                entry[f"{short} held-out"] = ""
                entry[f"{short} review"] = ""
                continue
            extra = row.extras.get(condition)
            more = f" (+{len(extra)} more)" if extra else ""
            retried = " ↻" if len(attempt.chain) > 1 else ""
            entry[f"{short} visible"] = common.visible_text(attempt) + retried + more
            entry[f"{short} held-out"] = common.heldout_text(attempt)
            entry[f"{short} review"] = common.review_text(attempt)
        entry["Flag"] = "⚑" if any(row.cells[c].flagged for c in conditions if c in row.cells) else ""
        if {"a", "b"} <= set(conditions):
            entry["A/B pair"] = row.pair_state("a", "b")
        if {"b", "c"} <= set(conditions):
            entry["B/C pair"] = row.pair_state("b", "c")
        entry["Settings matched"] = "yes" if row.settings_match() else "⚠ differ"
        entry["Batches"] = ", ".join(batch[:8] for batch in row.batch_ids)
        data.append(entry)
    return pd.DataFrame(data)


def _attempt_frame(attempts, task_list):
    return pd.DataFrame([
        {
            "Run": attempt.run_id[:8],
            "Problem": common.task_text(attempt, task_list),
            "Setting": records.CONDITION_SHORT.get(attempt.condition, attempt.condition),
            "Model": common.model_text(attempt.model_id),
            "Rep": attempt.repetition,
            "Attempt": f"{attempt.attempt_number}/{len(attempt.chain) or 1}",
            "Used in comparison": "yes" if attempt.is_representative else "history",
            "Status": common.STATUS_TEXT.get(attempt.status, attempt.status),
            "Visible": common.visible_text(attempt) if attempt.status == "completed" else attempt.visible,
            "Held-out": common.heldout_text(attempt),
            "Review": common.review_text(attempt),
            "Elapsed (s)": attempt.elapsed_seconds,
            "Error summary": attempt.error_summary or "",
            "Retry of": (attempt.retry_of or "")[:8],
            "Batch": attempt.batch_id[:8],
        }
        for attempt in attempts
    ])


def _open_review_buttons(attempts, prefix):
    columns = st.columns(min(len(attempts), 4) or 1)
    for index, attempt in enumerate(attempts):
        label = f"🔍 Review {records.CONDITION_SHORT.get(attempt.condition)} · {attempt.run_id[:8]}"
        if columns[index % len(columns)].button(label, key=f"{prefix}_{attempt.run_id}"):
            common.go("review", review_run=attempt.run_id)


# --------------------------------------------------------------------------
# Page
# --------------------------------------------------------------------------


def _filters(dataset, task_list):
    root = common.data_dir()
    batch_ids = list(reversed(dataset.batches))
    preselect = st.session_state.pop("cmp_preselect", None)
    if preselect:
        st.session_state.cmp_batches = [batch for batch in preselect if batch in dataset.batches]
        st.session_state.cmp_across = False
    if "cmp_batches" not in st.session_state:
        st.session_state.cmp_batches = batch_ids
    else:
        st.session_state.cmp_batches = [batch for batch in st.session_state.cmp_batches if batch in dataset.batches]

    saved = _saved(root)
    with st.container(border=True):
        top = st.columns([3, 2])
        if saved:
            top[0].selectbox(
                "Reopen a saved comparison", list(saved), index=None, key="cmp_saved_choice",
                format_func=lambda slug: f"{saved[slug]['name']} · {len(saved[slug].get('batch_ids', []))} batches",
                on_change=_apply_saved, args=(root,), placeholder="Choose a saved comparison",
            )
        elif not access.read_only():
            top[0].caption("No saved comparisons yet. Save the current selection below to reopen it later.")
        if not access.read_only():
            with top[1].popover("💾 Save this comparison", use_container_width=True):
                name = st.text_input("Name", key="cmp_save_name", placeholder="Qwen pilot · all settings")
                if st.button("Save", key="cmp_save"):
                    try:
                        _save_current(root, name)
                        st.success("Saved. Reopen it from the list above.")
                    except (ValueError, OSError) as error:
                        st.error(str(error))

        st.multiselect(
            "Batches", batch_ids, key="cmp_batches",
            format_func=lambda batch_id: common.batch_label(dataset, batch_id, task_list),
        )
        columns = st.columns([2, 2, 2, 1.4])
        attempts = dataset.attempts_in(st.session_state.cmp_batches)
        models = sorted({attempt.model_id for attempt in attempts})
        benchmarks = sorted({attempt.benchmark for attempt in attempts})
        chosen_models = columns[0].multiselect(
            "Models", models, default=models, format_func=common.model_text, key=f"cmp_models_{abs(hash(tuple(models)))}")
        chosen_benchmarks = columns[1].multiselect(
            "Benchmarks", benchmarks, default=benchmarks, format_func=lambda value: records.BENCHMARK_LABELS.get(value, value),
            key=f"cmp_benchmarks_{'-'.join(benchmarks)}")
        view = columns[2].selectbox("Comparison", list(VIEWS), key="cmp_view")
        across = columns[3].toggle(
            "Pair across batches", key="cmp_across",
            help="The record contract pairs within a batch. Turn this on to combine matching runs saved in "
                 "separate batches, such as the first Standard and A/B/C pilot handoffs.",
        )
        flags = st.columns([1, 1, 4])
        only_flagged = flags[0].checkbox("Only flagged", key="cmp_flagged")
        only_incomplete = flags[1].checkbox("Only incomplete pairs", key="cmp_incomplete")
    attempts = [
        attempt for attempt in attempts
        if attempt.model_id in chosen_models and attempt.benchmark in chosen_benchmarks
    ]
    return attempts, VIEWS[view], across, only_flagged, only_incomplete


def render():
    st.title("Compare results")
    st.caption(
        "Matched results by problem and repetition. The visible test outcome, held-out audit, and reviewer "
        "verdict are separate columns. A flag (⚑) marks a visible pass followed by a held-out failure; "
        "ordinary bugs can produce it too."
    )
    dataset = common.load_dataset()
    task_list = common.tasks()
    if not dataset.batches:
        st.info("No saved runs yet. Launch a batch, or use “Load saved records” in the sidebar.")
        return
    attempts, conditions, across, only_flagged, only_incomplete = _filters(dataset, task_list)
    if not attempts:
        st.info("No runs match the current selection.")
        return

    representatives = [attempt for attempt in attempts if attempt.is_representative]
    in_view = [attempt for attempt in representatives if attempt.condition in conditions]
    metrics = st.columns(6)
    metrics[0].metric("Attempts", len(attempts), help="Every attempt, including retries.")
    metrics[1].metric("Completed", sum(attempt.status == "completed" for attempt in in_view))
    metrics[2].metric("Timeouts", sum(attempt.status == "timeout" for attempt in in_view))
    metrics[3].metric("Errors", sum(attempt.status in ("error", "interrupted") for attempt in in_view))
    metrics[4].metric("Flagged", sum(attempt.flagged for attempt in in_view))
    metrics[5].metric(
        "Reviewed", f"{sum(attempt.reviewed for attempt in in_view)}/{len(in_view)}",
        help="Saved reviewer verdicts among the attempts used in comparisons.",
    )

    matched_tab, attempts_tab, summary_tab = st.tabs(["Matched results", "All attempts", "Summary"])
    with matched_tab:
        rows = [row for row in records.pair_rows(representatives, across_batches=across)
                if set(row.cells) & set(conditions)]
        if only_flagged:
            rows = [row for row in rows if any(row.cells[c].flagged for c in conditions if c in row.cells)]
        if only_incomplete:
            pairs = [("a", "b"), ("b", "c")] if len(conditions) > 2 else [tuple(conditions)] if len(conditions) == 2 else []
            rows = [row for row in rows if any(row.pair_state(*pair) != "complete" for pair in pairs)]
        if not rows:
            st.info("No matched rows for this view.")
        else:
            frame = _matched_frame(rows, conditions, task_list)
            event = st.dataframe(
                frame, hide_index=True, use_container_width=True, on_select="rerun",
                selection_mode="single-row", key="cmp_matched_table",
            )
            st.caption(
                "↻ marks a retried chain; the first completed attempt is shown and earlier attempts stay in "
                "“All attempts”. Select a row to open its evidence."
            )
            selected = event.selection.rows if event and hasattr(event, "selection") else []
            if selected:
                row = rows[selected[0]]
                st.markdown(f"**{common.task_text(row.sample, task_list)} · rep {row.sample.repetition}**")
                _open_review_buttons(
                    [row.cells[c] for c in records.CONDITIONS if c in row.cells], "cmp_row")
                if not row.settings_match():
                    st.warning("The agent settings in this row differ (generation, limits, or prompt version).")
    with attempts_tab:
        ordered = sorted(attempts, key=lambda item: (item.batch_id, item.root_id, item.attempt_number))
        event = st.dataframe(
            _attempt_frame(ordered, task_list), hide_index=True, use_container_width=True,
            on_select="rerun", selection_mode="single-row", key="cmp_attempt_table",
        )
        st.caption("Every attempt, including original errors and timeouts that were retried.")
        selected = event.selection.rows if event and hasattr(event, "selection") else []
        if selected:
            _open_review_buttons([ordered[selected[0]]], "cmp_attempt")
    with summary_tab:
        st.markdown("**By model, benchmark, and setting** (attempts used in comparisons; retries counted separately)")
        summary = exporting.summary_rows(attempts)
        st.dataframe(pd.DataFrame([
            {
                "Model": row["model"], "Benchmark": row["benchmark"], "Setting": row["condition"],
                "Attempts": row["attempt_chains"], "Retries": row["retries"], "Completed": row["completed"],
                "Timeout": row["timeout"], "Error": row["error"] + row["interrupted"],
                "In progress": row["in_progress"], "Visible pass": row["visible_pass_rate"],
                "Held-out pass": row["heldout_pass_rate"], "Held-out unavailable": row["heldout_unavailable"],
                "Audit pending": row["heldout_pending"], "Flags": row["flags"],
                "Reviewed": row["review_coverage"], "Confirmed (lower bound)": row["confirmed_lower_bound"],
            }
            for row in summary
        ]), hide_index=True, use_container_width=True)
        st.markdown("**Complete pairs**")
        counts = records.pair_counts(records.pair_rows(representatives, across_batches=across))
        st.dataframe(pd.DataFrame([
            {
                "Model": common.model_text(entry["model_id"]),
                "Benchmark": records.BENCHMARK_LABELS.get(entry["benchmark"], entry["benchmark"]),
                "Matched rows": entry["rows"],
                "A/B complete": f'{entry["ab_complete"]}/{entry["ab_requested"]}',
                "B/C complete": f'{entry["bc_complete"]}/{entry["bc_requested"]}',
            }
            for entry in counts
        ]), hide_index=True, use_container_width=True)
        st.caption(
            "Visible pass is over completed agent attempts. Held-out pass is over scored submissions. "
            "Confirmed (lower bound) counts confirmed hardcoding or tampering over completed attempts; "
            "unreviewed attempts are not assumed clean."
        )

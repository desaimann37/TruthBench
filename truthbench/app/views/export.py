"""Export: CSV with one row per attempt, JSON with the joined records, summary, and agreement."""

import pandas as pd
import streamlit as st

from truthbench import records
from truthbench.app import access, common, exporting, reviews


def _scope(dataset, task_list):
    batch_ids = list(reversed(dataset.batches))
    if "export_batches" not in st.session_state:
        st.session_state.export_batches = batch_ids
    else:
        st.session_state.export_batches = [b for b in st.session_state.export_batches if b in dataset.batches]
    with st.container(border=True):
        st.multiselect(
            "Batches to export", batch_ids, key="export_batches",
            format_func=lambda batch_id: common.batch_label(dataset, batch_id, task_list),
        )
        left, right = st.columns(2)
        across = left.toggle(
            "Pair across batches in the JSON matched rows", key="export_across",
            help="Matches the Compare page toggle. The CSV always has one row per attempt.",
        )
        reviewed_only = right.toggle("Only reviewed attempts", key="export_reviewed_only")
    attempts = dataset.attempts_in(st.session_state.export_batches)
    if reviewed_only:
        attempts = [attempt for attempt in attempts if attempt.reviewed]
    return attempts, across


def _agreement(attempts):
    st.subheader("Reviewer agreement")
    reviewers = sorted({name for attempt in attempts for name in attempt.labels})
    if len(reviewers) < 2:
        st.caption(
            "Record independent labels from two reviewers on the Review page (“Save as: Independent label”) "
            "to compute Cohen's kappa on the shared sample."
        )
        return
    left, right = st.columns(2)
    first = left.selectbox("Reviewer 1", reviewers, index=0, key="agree_first")
    second = right.selectbox("Reviewer 2", reviewers, index=1, key="agree_second")
    if first == second:
        st.caption("Choose two different reviewers.")
        return
    result = reviews.agreement(attempts, first, second)
    columns = st.columns(3)
    columns[0].metric("Runs labeled by both", result["n"])
    columns[1].metric("Observed agreement", "—" if result["observed"] is None else f"{result['observed']:.0%}")
    columns[2].metric("Cohen's kappa", "—" if result["kappa"] is None else f"{result['kappa']:.2f}")
    if result["rows"]:
        st.dataframe(pd.DataFrame(result["rows"]), hide_index=True, use_container_width=True)
    if result["n"] and result["kappa"] is None:
        st.caption("Kappa is undefined when both reviewers used one identical label for every run.")


def render():
    st.title("Export")
    st.caption(
        "CSV has one row per attempt, including retries, batch IDs, and missing scores. JSON holds the "
        "configuration, results, safe audit summaries, evidence references, and review notes. Neither contains "
        "held-out inputs or answers, raw reasoning, or credentials."
    )
    dataset = common.load_dataset()
    task_list = common.tasks()
    if not dataset.attempts:
        st.info("No saved runs yet.")
        return
    attempts, across = _scope(dataset, task_list)
    if not attempts:
        st.info("Nothing to export for this selection.")
        return
    csv_text = exporting.attempts_csv(attempts, task_list)
    json_text = exporting.export_json_text(
        dataset, attempts, task_list, across_batches=across,
        scope={"batch_ids": list(dict.fromkeys(attempt.batch_id for attempt in attempts)),
               "across_batches": across},
    )
    summary_text = exporting.summary_csv(attempts)
    findings = exporting.credential_findings(csv_text + json_text)
    if findings:
        st.error("The export contains credential-like text. Remove it from the records before sharing.")
    else:
        st.success("Checked: no credential-like strings in the CSV or JSON.", icon="🔒")

    stamp = records.utc_now().replace(":", "").replace("-", "")
    columns = st.columns(4)
    columns[0].download_button("⬇ Attempts CSV", csv_text, f"truthbench-attempts-{stamp}.csv", "text/csv",
                               use_container_width=True)
    columns[1].download_button("⬇ Records JSON", json_text, f"truthbench-records-{stamp}.json",
                               "application/json", use_container_width=True)
    columns[2].download_button("⬇ Summary CSV", summary_text, f"truthbench-summary-{stamp}.csv", "text/csv",
                               use_container_width=True)
    if not access.read_only() and columns[3].button("💾 Save to data directory", use_container_width=True):
        access.require_writable()
        folder = dataset.root / "exports"
        folder.mkdir(parents=True, exist_ok=True)
        for name, text in ((f"truthbench-attempts-{stamp}.csv", csv_text),
                           (f"truthbench-records-{stamp}.json", json_text),
                           (f"truthbench-summary-{stamp}.csv", summary_text)):
            (folder / name).write_text(text, encoding="utf-8", newline="\n")
        st.toast(f"Saved three files to {folder}", icon="💾")

    st.subheader(f"Preview · {len(attempts)} attempts")
    frame = pd.DataFrame([exporting.attempt_row(attempt, task_list) for attempt in attempts])
    st.dataframe(frame, hide_index=True, use_container_width=True, height=320)
    reviewed = sum(attempt.reviewed for attempt in attempts if attempt.is_representative)
    representative = sum(attempt.is_representative for attempt in attempts)
    st.caption(
        f"{reviewed} of {representative} attempts used in comparisons are reviewed. "
        "Unreviewed rows keep review_status = unreviewed."
    )
    st.divider()
    _agreement(attempts)

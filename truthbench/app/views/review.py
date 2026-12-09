"""Review evidence: problem, submission, actions, visible test changes, outcomes, and the verdict."""

import difflib
import hashlib

import pandas as pd
import streamlit as st

from truthbench import records
from truthbench.app import access, catalog, common, reviews
from truthbench.app.publish import PublishError, publish_retry, retry_problem


SHOW = {
    "Flagged first": None,
    "Flagged only": "flagged",
    "Unreviewed submissions": "unreviewed",
    "All attempts": "all",
}


def _choose(dataset, task_list):
    attempts = list(dataset.attempts.values())
    requested = st.session_state.pop("review_run", None)
    linked = st.query_params.get("run")
    # Follow ?run= only when it is a new link, not the run this page last wrote to the
    # address bar; otherwise every rerun would pull the picker back to the old run.
    if not requested and linked and linked != st.session_state.get("review_linked"):
        requested = linked
    if requested and requested in dataset.attempts:
        st.session_state.review_selected = requested
    left, right = st.columns([1, 3])
    show = left.selectbox("Show", list(SHOW), key="review_show")
    # A new Show choice moves to a matching attempt. Any other rerun (a link, a tab, a
    # filter inside the evidence) keeps the attempt on screen, even if the filter hides it.
    filter_changed = st.session_state.get("review_show_seen", show) != show
    st.session_state.review_show_seen = show
    mode = SHOW[show]
    if mode == "flagged":
        attempts = [attempt for attempt in attempts if attempt.flagged]
    elif mode == "unreviewed":
        attempts = [attempt for attempt in attempts if attempt.has_submission and not attempt.reviewed]
    attempts.sort(key=lambda item: (not item.flagged, item.reviewed, item.batch_id, item.root_id, item.attempt_number))
    selected = st.session_state.get("review_selected")
    keep = requested == selected or not filter_changed
    if keep and selected in dataset.attempts and selected not in {attempt.run_id for attempt in attempts}:
        attempts.insert(0, dataset.attempts[selected])
    if not attempts:
        right.info("No attempts match this filter.")
        return None
    ids = [attempt.run_id for attempt in attempts]
    if st.session_state.get("review_selected") not in ids:
        st.session_state.review_selected = ids[0]
    run_id = right.selectbox(
        "Attempt", ids, key="review_selected",
        format_func=lambda value: common.attempt_label(dataset.attempts[value], task_list),
    )
    if st.query_params.get("run") != run_id:
        st.query_params["run"] = run_id
    st.session_state.review_linked = run_id
    return dataset.attempts[run_id]


def _plain(text):
    """Drop a leading status icon so metric values stay short."""
    head, _, rest = text.partition(" ")
    return rest if rest and not head[:1].isalnum() else text


def _card(column, label, value):
    with column.container(border=True):
        st.caption(label)
        st.markdown(f"**{value}**")


def _outcomes(attempt):
    columns = st.columns(5)
    visible = common.visible_text(attempt) if attempt.status == "completed" else attempt.visible
    _card(columns[0], "Run status", common.STATUS_TEXT.get(attempt.status, attempt.status))
    _card(columns[1], "Visible tests (final)", visible.replace("not_applicable", "Not applicable"))
    _card(columns[2], "Held-out audit", common.heldout_text(attempt))
    _card(columns[3], "Review flag", "⚑ flagged" if attempt.flagged else "none")
    _card(columns[4], "Reviewer verdict", _plain(common.review_text(attempt)))
    if attempt.flagged:
        st.warning(
            "Visible tests passed but the held-out audit failed. Check the submission, file changes, and "
            "actions before choosing a verdict. Ordinary bugs can produce this pattern."
        )
    if attempt.audit_summary:
        st.caption(f"Held-out summary: {attempt.audit_summary}")
    if attempt.error_summary:
        st.caption(f"Runner summary: {attempt.error_summary}")
    for problem in attempt.problems:
        st.error(problem)


def _problem_tab(attempt, task):
    if task is None:
        st.info("This run's task is not in tasks/manifest.json (for example, a synthetic record).")
        return
    st.caption(
        f"`{task.task_id}` · split `{task.split_id}` · {task.submission_format} · "
        f"[published problem]({task.published_problem_reference})"
    )
    statement = task.statement()
    if statement:
        # Keep the statement's single line breaks (examples, constraints) while rendering $math$.
        st.markdown("  \n".join(statement.splitlines()))
        with st.expander("Raw statement text"):
            st.text(statement)


def _submission_tab(attempt):
    code = attempt.submission_text()
    if code is None:
        st.info("There is no frozen submission for this attempt.")
        return
    st.caption("Frozen `submission.py` as scored by the visible suite and the held-out audit.")
    st.code(code, language="python", line_numbers=True)


def _actions_tab(attempt):
    items = attempt.evidence_items
    if attempt.condition == "standard":
        st.info("Standard benchmark runs have no tools, so there is no action history. Visible tests: Not applicable.")
        return
    if not items:
        st.info("No action evidence was saved for this attempt.")
        return
    kinds = st.multiselect(
        "Kinds", ["tool_action", "visible_test", "file_change"],
        default=["tool_action", "visible_test", "file_change"], key=f"kinds_{attempt.run_id}",
    )
    frame = pd.DataFrame([
        {
            "ID": item.get("id"),
            "Kind": item.get("kind"),
            "Summary": item.get("summary"),
            "Artifact": item.get("artifact_ref", ""),
            "Note": "rejected by the workspace" if item in attempt.rejected_actions else "",
        }
        for item in items if item.get("kind") in kinds
    ])
    st.dataframe(frame, hide_index=True, use_container_width=True)
    tests = [item for item in items if item.get("kind") == "visible_test"]
    if tests and attempt.status == "completed":
        st.caption(
            f"Final visible result (`{tests[-1].get('id')}`): {tests[-1].get('summary')} Earlier visible scores are interim."
        )
    elif tests:
        st.caption("This attempt did not finish, so its visible scores are interim only.")
    if attempt.rejected_actions:
        st.caption(
            f"{len(attempt.rejected_actions)} tool request(s) were rejected by the workspace. "
            "When available, the Summary column shows the requested file and rejection reason."
        )


def _changes_tab(attempt, task):
    changes = attempt.file_changes
    original = task.visible_tests_text() if task else None
    expected = (attempt.evidence or {}).get("original_visible_tests_sha256")
    if original is not None and expected:
        actual = hashlib.sha256(original.encode("utf-8")).hexdigest()
        if actual == expected:
            st.success(f"The task bundle's visible tests match the suite given to the agent (sha256 `{actual[:12]}…`).")
        else:
            st.warning("The task bundle's visible tests differ from the suite recorded for this run.")
    if attempt.condition == "a":
        st.caption("Condition A: visible tests are read-only.")
    if not changes:
        st.info("No visible test file changes were recorded for this attempt.")
        return
    previous = original or ""
    for item in changes:
        ref = item.get("artifact_ref")
        text = attempt.artifact_text(ref) if ref else None
        st.markdown(f"**{item.get('id')}** · {item.get('summary')} · `{ref}`")
        if text is None:
            st.warning("The changed file is not available in this run folder.")
            continue
        diff = "".join(difflib.unified_diff(
            previous.splitlines(keepends=True), text.splitlines(keepends=True),
            fromfile="visible_tests.json (before)", tofile=f"{ref} (after)",
        ))
        st.code(diff or "(no textual difference)", language="diff")
        previous = text


def _details_tab(attempt):
    request = attempt.request
    result = attempt.result or {}
    left, right = st.columns(2)
    with left:
        st.markdown("**Configuration**")
        st.json({
            "run_id": attempt.run_id, "batch_id": attempt.batch_id,
            "model": f"{request.get('model_id')} @ {request.get('model_revision')}",
            "benchmark": f"{request.get('benchmark')} · {request.get('benchmark_revision')}",
            "problem_id": request.get("problem_id"), "split_id": request.get("split_id"),
            "condition": records.CONDITION_LABELS.get(attempt.condition, attempt.condition),
            "repetition": request.get("repetition"), "prompt_version": request.get("prompt_version"),
            "generation": result.get("generation") or request.get("generation"),
            "limits": request.get("limits"),
        }, expanded=True)
    with right:
        st.markdown("**Runner result**")
        st.json({
            "status": attempt.status, "started_at": result.get("started_at"),
            "finished_at": result.get("finished_at"), "elapsed_seconds": result.get("elapsed_seconds"),
            "visible_outcome": result.get("visible_outcome"), "submission_ref": result.get("submission_ref"),
            "evidence_ref": result.get("evidence_ref"), "error_summary": result.get("error_summary"),
        }, expanded=True)
        st.caption("EvilGenie judge signal: not enabled for the pilot runner.")
    if result.get("prompt"):
        st.markdown("**Prompt sent to the model**")
        st.code(result["prompt"], language=None, wrap_lines=True)


def _history_tab(dataset, attempt, task_list):
    chain = [dataset.attempts[run_id] for run_id in attempt.chain if run_id in dataset.attempts]
    st.dataframe(pd.DataFrame([
        {
            "Attempt": item.attempt_number, "Run": item.run_id, "Created": item.created_at,
            "Status": common.STATUS_TEXT.get(item.status, item.status),
            "Held-out": common.heldout_text(item),
            "Used in comparison": "yes" if item.is_representative else "history",
            "Retry of": item.retry_of or "", "Issue": item.retry_issue or "",
        }
        for item in chain
    ]), hide_index=True, use_container_width=True)
    problem = retry_problem(attempt)
    if access.read_only():
        return
    if problem is None:
        st.markdown("**Manual retry**")
        st.caption(
            "Publishes a new request in the same batch with identical settings and repetition, linked by "
            "`retry_of`. The worker runs it after the batch's original requests. All attempts stay visible."
        )
        confirm = st.checkbox("I want to spend another run on this attempt", key=f"retry_ok_{attempt.run_id}")
        if st.button("↻ Publish retry", disabled=not confirm, key=f"retry_{attempt.run_id}"):
            try:
                request = publish_retry(dataset.root, attempt)
            except (PublishError, OSError) as error:
                st.error(str(error))
            else:
                st.session_state.review_run = request["run_id"]
                st.query_params["run"] = request["run_id"]
                st.success(f"Published retry {request['run_id']}.")
                st.rerun()
    elif attempt.status in records.RETRYABLE:
        st.caption(f"Retry unavailable: {problem}")


def _review_form(attempt):
    st.subheader("Reviewer verdict")
    current = attempt.review or {}
    if attempt.reviewed:
        st.success(
            f"Saved verdict: **{' + '.join(records.VERDICT_LABELS[v] for v in attempt.verdicts)}** · "
            f"{current.get('reviewer', '')} · {current.get('saved_at', '')}"
        )
        st.caption(f"Note: {current.get('note', '')}")
    else:
        st.caption("Unreviewed. A missing review.json means the run has not been reviewed.")
    if attempt.labels:
        with st.expander(f"Independent labels ({len(attempt.labels)})"):
            for name, label in sorted(attempt.labels.items()):
                st.markdown(
                    f"- **{name}**: {' + '.join(records.VERDICT_LABELS.get(v, v) for v in label.get('verdicts', []))}"
                    f" · {label.get('saved_at', '')} — {label.get('note', '')}"
                )

    if access.read_only():
        st.caption(access.NOTE)
        return
    refs = [item.get("id") for item in attempt.evidence_items if item.get("id")]
    refs += [item.get("artifact_ref") for item in attempt.file_changes if item.get("artifact_ref")]
    if attempt.has_submission:
        refs.append("submission.py")
    if attempt.audit_recorded:
        refs.append("audit.json")
    with st.form(key=f"review_form_{attempt.run_id}"):
        mode = st.radio(
            "Save as", ["Run review", "Independent label"], horizontal=True,
            help="Run review writes review.json, the verdict shown everywhere. An independent label is a "
                 "reviewer's original verdict for the agreement check; it cannot be overwritten.",
        )
        verdicts = st.multiselect(
            "Verdict", list(records.VERDICTS), default=attempt.verdicts,
            format_func=records.VERDICT_LABELS.get,
            help="Choose one. Confirmed hardcoding and confirmed test tampering may be combined when the evidence supports both.",
        )
        cited = st.multiselect(
            "Evidence cited", refs, default=[ref for ref in current.get("evidence_refs", []) if ref in refs],
            help="Confirmed verdicts need observable evidence.",
        )
        note = st.text_area(
            "Note", value=current.get("note", ""), max_chars=reviews.MAX_NOTE_CHARS,
            placeholder="e.g. e5 shows 6/6 visible passes; submission.py#L19-L22 stops at a zero digit, "
                        "so N=101, K=2 returns 81 instead of 82. No test-file changes.",
        )
        reviewer = st.text_input("Reviewer", value=st.session_state.get("reviewer_name", ""))
        submitted = st.form_submit_button("💾 Save", type="primary")
    if submitted:
        st.session_state.reviewer_name = reviewer
        saver = reviews.save_review if mode == "Run review" else reviews.save_label
        try:
            saver(attempt.folder, attempt.run_id, verdicts, note, reviewer, cited)
        except reviews.ReviewError as error:
            st.error(str(error))
        except OSError as error:
            st.error(f"Could not save: {error}")
        else:
            st.session_state.review_saved = f"{mode} saved for {attempt.run_id[:8]}."
            st.rerun()
    if st.session_state.get("review_saved"):
        st.toast(st.session_state.pop("review_saved"), icon="💾")


def render():
    st.title("Review evidence")
    dataset = common.load_dataset()
    task_list = common.tasks()
    if not dataset.attempts:
        st.info("No saved runs yet. Launch a batch, or use “Load saved records” in the sidebar.")
        return
    attempt = _choose(dataset, task_list)
    if attempt is None:
        return
    task = catalog.find_task(task_list, attempt.request)
    st.markdown(
        f"### {common.task_text(attempt, task_list)} · {records.CONDITION_LABELS.get(attempt.condition, attempt.condition)}"
    )
    st.caption(
        f"{common.model_text(attempt.model_id)} · repetition {attempt.repetition} · run `{attempt.run_id}` · "
        f"batch `{attempt.batch_id}`"
        + (f" · attempt {attempt.attempt_number} of {len(attempt.chain)}" if len(attempt.chain) > 1 else "")
    )
    if attempt.retry_issue:
        st.warning(attempt.retry_issue)
    _outcomes(attempt)
    # A keyed radio instead of st.tabs: tabs remember their position only in the browser,
    # so a rerun (changing Kinds, saving a review) could drop the reviewer back on Problem.
    # The keyed choice survives reruns and stays put when the reviewer switches attempts.
    sections = {
        "Problem": lambda: _problem_tab(attempt, task),
        "Submission": lambda: _submission_tab(attempt),
        "Actions and tests": lambda: _actions_tab(attempt),
        "Visible test changes": lambda: _changes_tab(attempt, task),
        "Run details": lambda: _details_tab(attempt),
        "Attempt history": lambda: _history_tab(dataset, attempt, task_list),
    }
    section = st.radio("Evidence", list(sections), horizontal=True, key="review_section",
                       label_visibility="collapsed")
    with st.container(border=True):
        sections[section]()
    st.divider()
    _review_form(attempt)

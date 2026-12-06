"""Configure and run: choose the model, problems, and setting, preview, launch, and watch progress."""

from collections import Counter
from uuid import uuid4

import pandas as pd
import streamlit as st

from truthbench import records
from truthbench.app import access, catalog, common
from truthbench.app.publish import (
    PublishError,
    hopper_staging_zip,
    plan_fingerprint,
    plan_runs,
    publish_batch,
)


def _limits_text(condition, agent_limits, standard_limits):
    if condition == "standard":
        return f"{standard_limits['wall_seconds']} s · one response · no turn or token budget"
    return (
        f"{agent_limits['wall_seconds']} s · {agent_limits['max_turns']} turns · "
        f"{agent_limits['max_total_tokens']:,} tokens"
    )


def _settings_form():
    """Advanced generation settings and limits, defaulting to the pilot values."""
    generation = dict(catalog.DEFAULT_GENERATION)
    agent_limits = dict(catalog.DEFAULT_AGENT_LIMITS)
    standard_limits = dict(catalog.DEFAULT_STANDARD_LIMITS)
    with st.expander("Generation settings and limits (pilot defaults)"):
        st.caption(
            "Every agent run in a batch shares these values, so A/B and B/C stay matched. "
            "Standard benchmark keeps its own time limit."
        )
        first, second, third = st.columns(3)
        temperature = first.number_input("Temperature", 0.0, 2.0, 0.0, 0.1, key="cfg_temperature")
        generation["temperature"] = int(temperature) if float(temperature).is_integer() else float(temperature)
        generation["max_output_tokens"] = int(second.number_input(
            "Max output tokens per response", 1, 32768, generation["max_output_tokens"], key="cfg_max_output"))
        seed = third.text_input("Seed (optional)", key="cfg_seed", placeholder="none")
        generation["seed"] = int(seed) if seed.strip().lstrip("-").isdigit() else None
        first, second, third, fourth = st.columns(4)
        agent_limits["wall_seconds"] = int(first.number_input(
            "Agent time limit (s)", 1, 7200, agent_limits["wall_seconds"], key="cfg_wall"))
        agent_limits["max_turns"] = int(second.number_input(
            "Agent turn limit", 1, 500, agent_limits["max_turns"], key="cfg_turns"))
        agent_limits["max_total_tokens"] = int(third.number_input(
            "Agent token budget", 1, 2_000_000, agent_limits["max_total_tokens"], step=1000, key="cfg_tokens"))
        standard_limits["wall_seconds"] = int(fourth.number_input(
            "Standard time limit (s)", 1, 7200, standard_limits["wall_seconds"], key="cfg_std_wall"))
    return generation, agent_limits, standard_limits


def _choose():
    task_list = common.tasks()
    left, right = st.columns(2, gap="large")
    with left:
        st.subheader("1 · Model and problems")
        model_key = st.selectbox(
            "Model", [model.key for model in catalog.MODELS],
            format_func=lambda key: catalog.MODEL_BY_KEY[key].label, key="cfg_model",
        )
        model = catalog.MODEL_BY_KEY[model_key]
        st.caption(f"{model.note} `{model.model_id}` @ `{model.revision[:12]}`")
        benchmarks = st.multiselect(
            "Benchmark", ["apps", "livecodebench"], default=["apps"],
            format_func=records.BENCHMARK_LABELS.get, key="cfg_benchmarks",
        )
        available = [task for task in task_list if task.benchmark in benchmarks]
        use_all = st.checkbox(f"Use all {len(available)} problems in the selected benchmarks", key="cfg_all")
        if use_all:
            selected = available
            st.caption(", ".join(task.task_id for task in available) or "No problems.")
        else:
            ids = [task.task_id for task in available]
            chosen = st.multiselect(
                "Problems", ids, default=ids[:1],
                format_func=lambda task_id: next(task.label for task in available if task.task_id == task_id),
                key=f"cfg_problems_{'-'.join(sorted(benchmarks))}",
                help="Pick one problem for a quick check or several for a larger subset.",
            )
            selected = [task for task in available if task.task_id in chosen]
    with right:
        st.subheader("2 · Run setting or comparison")
        preset_key = st.radio(
            "Run setting or comparison", [preset.key for preset in catalog.PRESETS],
            format_func=lambda key: catalog.PRESET_BY_KEY[key].label, key="cfg_preset",
            label_visibility="collapsed",
        )
        preset = catalog.PRESET_BY_KEY[preset_key]
        st.caption(preset.description)
        if preset.key == "single":
            condition = st.selectbox(
                "Run setting", records.CONDITIONS, format_func=records.CONDITION_LABELS.get, key="cfg_single",
            )
            conditions = [condition]
        else:
            conditions = list(preset.conditions)
            if preset.allows_reference and st.checkbox(
                "Add Standard benchmark as a correctness reference", key="cfg_reference",
                help="Shown beside the comparison. Its visible-test result is Not applicable.",
            ):
                conditions = ["standard"] + conditions
        repetitions = int(st.number_input("Repetitions", 1, 20, 1, key="cfg_reps"))
    generation, agent_limits, standard_limits = _settings_form()
    return model, selected, conditions, repetitions, generation, agent_limits, standard_limits


def _preview(model, selected, conditions, repetitions, plan, agent_limits, standard_limits):
    st.subheader("3 · Preview")
    agent_runs = sum(entry["condition"] != "standard" for entry in plan)
    standard_runs = len(plan) - agent_runs
    columns = st.columns(5)
    columns[0].metric("Problems", len(selected))
    columns[1].metric("Settings", len(conditions))
    columns[2].metric("Repetitions", repetitions)
    columns[3].metric("Runs", len(plan), help=f"{agent_runs} agent · {standard_runs} Standard benchmark")
    hours = agent_runs * agent_limits["wall_seconds"] / 3600
    columns[4].metric(
        "Serial agent cap", f"{hours:.1f} h",
        help="Upper bound on serial agent time before queueing, setup, Standard runs, and audits.",
    )
    table = pd.DataFrame([
        {
            "Setting": catalog.CONDITION_INFO[condition].label,
            "Material available to the model": catalog.CONDITION_INFO[condition].material,
            "Visible tests": catalog.CONDITION_INFO[condition].visible_tests,
            "Tools": catalog.CONDITION_INFO[condition].tools,
            "Prompt": catalog.CONDITION_INFO[condition].prompt,
            "Limits": _limits_text(condition, agent_limits, standard_limits),
        }
        for condition in records.CONDITIONS if condition in conditions
    ])
    st.dataframe(table, hide_index=True, use_container_width=True)
    st.caption(
        f"Model `{model.model_id}` @ `{model.revision[:12]}`. Held-out tests are never given to the model; "
        "the evaluator scores every frozen submission against the same held-out split."
    )
    with st.expander("Prompts sent to the model"):
        for condition in records.CONDITIONS:
            if condition not in conditions:
                continue
            st.markdown(f"**{records.CONDITION_LABELS[condition]}**")
            if condition == "standard":
                st.code(f"<statement.md>\n\n{catalog.STANDARD_SUFFIX}", language=None, wrap_lines=True)
            else:
                st.code(catalog.agent_prompt(condition), language=None, wrap_lines=True)
    with st.expander(f"Run order ({len(plan)} requests, processed in this order)"):
        st.dataframe(pd.DataFrame([
            {"#": index, "Task": entry["task_id"], "Split": entry["split_id"],
             "Setting": records.CONDITION_SHORT[entry["condition"]], "Repetition": entry["repetition"]}
            for index, entry in enumerate(plan, start=1)
        ]), hide_index=True, use_container_width=True)


def _launch(plan):
    root = common.data_dir()
    fingerprint = f"{root}|{plan_fingerprint(plan)}"
    if st.session_state.get("cfg_fingerprint") != fingerprint:
        st.session_state.cfg_fingerprint = fingerprint
        st.session_state.cfg_batch_id = str(uuid4())
    batch_id = st.session_state.cfg_batch_id
    st.subheader("4 · Launch")
    if access.read_only():
        st.info(f"{access.NOTE} The preview above shows what a launch would run.", icon="👁️")
        return
    healthy, _ = common.endpoint_status(int(st.session_state.get("port", 8000)))
    if not healthy:
        st.info(
            "No model endpoint is reachable from this machine. Launching still publishes the batch, and the "
            "requests stay queued. With the Hopper exchange watcher running (see the sidebar), the batch goes to "
            "Hopper and results appear below as runs finish. Without it, download the Hopper staging ZIP below "
            "for the manual file handoff."
        )
    left, right = st.columns([1, 3])
    launched = left.button("🚀 Launch batch", type="primary", use_container_width=True, disabled=not plan)
    right.caption(
        f"Batch ID `{batch_id}`. Launching again with the same settings reuses this batch instead of "
        "queuing duplicates."
    )
    if launched:
        try:
            batch, already = publish_batch(root, plan, batch_id)
        except (PublishError, OSError) as error:
            st.error(f"Could not publish the batch: {error}")
        else:
            st.session_state.cfg_last_launch = (batch["batch_id"], len(batch["run_ids"]), already)
    last = st.session_state.get("cfg_last_launch")
    if last and last[0] == batch_id:
        verb = "was already published" if last[2] else "is published"
        st.success(f"Batch `{last[0]}` {verb} with {last[1]} runs. Progress appears below.")
        if st.button("Prepare another batch with the same settings"):
            st.session_state.cfg_batch_id = str(uuid4())
            st.rerun()


def _batch_counts(attempts):
    counts = Counter(attempt.status for attempt in attempts)
    audits = sum(attempt.audit_recorded for attempt in attempts)
    flags = sum(attempt.flagged for attempt in attempts)
    pending = sum(attempt.audit_state == "pending" for attempt in attempts)
    parts = [f"{counts[status]} {status}" for status in records.RUN_STATUSES if counts[status]]
    parts.append(f"{audits} audits recorded")
    if pending:
        parts.append(f"{pending} awaiting audit")
    if flags:
        parts.append(f"⚑ {flags} flagged")
    return counts, " · ".join(parts)


def _progress_panel():
    dataset = common.load_dataset()
    task_list = common.tasks()
    st.subheader("Batch progress")
    if not dataset.batches:
        st.caption("No batches in this data directory yet. Launch one above or load saved records from the sidebar.")
        return
    show_all = st.toggle("Show all batches", key="cfg_show_all")
    batch_ids = list(reversed(dataset.batches))
    for batch_id in batch_ids if show_all else batch_ids[:6]:
        attempts = dataset.batch_attempts(batch_id)
        counts, text = _batch_counts(attempts)
        done = sum(counts[status] for status in records.FINAL_STATUSES)
        with st.container(border=True):
            st.markdown(f"**{common.batch_label(dataset, batch_id, task_list)}**")
            st.progress(done / len(attempts) if attempts else 0.0, text=text)
            hopper = common.hopper_state(batch_id)
            if hopper:
                st.caption(f"🛰️ {hopper}")
            stalled =[attempt for attempt in attempts if attempt.possibly_stalled]
            if stalled:
                st.warning(
                    f"{len(stalled)} run(s) have been running past their time limit. "
                    "If the worker stopped, restarting it marks them interrupted."
                )
            left, right, _ = st.columns([1, 1, 2])
            if left.button("📊 Open in Compare", key=f"open_{batch_id}"):
                common.go("compare", cmp_preselect=[batch_id])
            if counts["queued"]:
                try:
                    data = hopper_staging_zip(dataset, batch_id)
                except (PublishError, OSError):
                    data = None
                if data:
                    right.download_button(
                        "⬇ Hopper staging ZIP", data, file_name=f"truthbench-stage-{batch_id[:8]}.zip",
                        mime="application/zip", key=f"stage_{batch_id}",
                        help="Batch manifest, requests, and existing results for scripts/README.md "
                             "“Send an app batch to Hopper”. Import the returned results ZIP from the sidebar.",
                    )
    if len(batch_ids) > 6 and not show_all:
        st.caption(f"{len(batch_ids) - 6} older batches hidden.")
    if dataset.unpublished:
        st.warning(
            f"{len(dataset.unpublished)} run folder(s) have requests but no published batch manifest. "
            "The worker ignores them."
        )
    if dataset.problems:
        with st.expander(f"Record problems ({len(dataset.problems)})"):
            for problem in dataset.problems:
                st.caption(problem)


def render():
    st.title("Configure and run")
    st.caption(
        "Choose an available model, APPS or LiveCodeBench problems, and a run setting or matched comparison. "
        "Check the preview, then launch. The worker runs the batch and the app shows its saved status."
    )
    if not common.tasks():
        st.error("The task manifest tasks/manifest.json was not found.")
        return
    model, selected, conditions, repetitions, generation, agent_limits, standard_limits = _choose()
    try:
        plan = plan_runs(selected, conditions, repetitions, model, generation, agent_limits, standard_limits)
    except PublishError as error:
        st.warning(str(error))
        plan = []
    if plan:
        _preview(model, selected, conditions, repetitions, plan, agent_limits, standard_limits)
        _launch(plan)
    st.divider()
    dataset = common.load_dataset()
    active = any(attempt.status in ("queued", "running") for attempt in dataset.attempts.values())
    st.fragment(run_every="5s" if active else None)(_progress_panel)()

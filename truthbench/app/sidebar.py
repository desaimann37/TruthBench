"""Sidebar: data directory, saved-record import, and runner connection."""

import os

import streamlit as st

from truthbench.app import access, catalog, common, importer


def _import_folders(folders):
    root = common.data_dir()
    report = importer.ImportReport()
    for folder in folders:
        report.merge(importer.import_folder(root, folder))
    return report


def _show_report(report):
    st.session_state["import_message"] = report.summary
    if report.conflicts:
        st.session_state["import_conflicts"] = report.conflicts[:20]
    else:
        st.session_state.pop("import_conflicts", None)


def _render_read_only():
    """Counts and a reload button only: no data-directory field, imports, or runner controls."""
    root = common.data_dir()
    with st.sidebar:
        st.info(access.NOTE, icon="👁️")
        batches = list((root / "batches").glob("*.json")) if (root / "batches").is_dir() else []
        runs = list((root / "runs").glob("*/request.json")) if (root / "runs").is_dir() else []
        st.caption(f"{len(batches)} batches · {len(runs)} run requests")
        if st.button("↻ Reload records", use_container_width=True):
            st.rerun()


def render_sidebar():
    if access.read_only():
        _render_read_only()
        return
    root = common.data_dir()
    with st.sidebar:
        st.markdown("#### Data directory")
        st.text_input(
            "Data directory",
            key="data_dir",
            label_visibility="collapsed",
            help="The app and the worker share this folder (TRUTHBENCH_DATA_DIR). Keep it outside Git.",
        )
        batches = list((root / "batches").glob("*.json")) if (root / "batches").is_dir() else []
        runs = list((root / "runs").glob("*/request.json")) if (root / "runs").is_dir() else []
        st.caption(f"{len(batches)} batches · {len(runs)} run requests")
        if st.button("↻ Reload records", use_container_width=True):
            st.rerun()

        with st.expander("Load saved records", expanded=not runs):
            handoffs = importer.find_handoffs(catalog.REPO_ROOT)
            names = {folder.relative_to(catalog.REPO_ROOT).as_posix(): folder for folder in handoffs}
            team_handoffs = [folder for name, folder in names.items() if name.startswith("team/")]
            st.caption(
                "Copies saved batches and runs into the data directory. "
                "Existing records are never overwritten."
            )
            if team_handoffs and st.button(
                f"Load all team handoffs ({len(team_handoffs)})", use_container_width=True,
                help="Merges every team/<owner>/handoffs/<name>/ folder: the full Qwen pilot and the Devstral check.",
            ):
                _show_report(_import_folders(team_handoffs))
                st.rerun()
            chosen = st.multiselect("Handoff folders", list(names), key="import_choice")
            if chosen and st.button("Import selected folders", use_container_width=True):
                _show_report(_import_folders(names[name] for name in chosen))
                st.rerun()
            upload = st.file_uploader("Handoff or Hopper result ZIP", type="zip", key="import_zip")
            if upload is not None and st.button("Import ZIP", use_container_width=True):
                try:
                    _show_report(importer.import_zip(root, upload))
                except ValueError as error:
                    st.session_state["import_message"] = f"Import failed: {error}"
                st.rerun()
            if st.session_state.get("import_message"):
                st.info(st.session_state["import_message"])
                for conflict in st.session_state.get("import_conflicts", []):
                    st.caption(f"Conflict kept unchanged: `{conflict}`")

        st.markdown("#### Runner")
        if "port" not in st.session_state:
            st.session_state.port = int(os.environ.get("TRUTHBENCH_PORT", "8000"))
        port = st.number_input("Model endpoint port", min_value=1, max_value=65535, step=1, key="port")
        healthy, served = common.endpoint_status(int(port))
        if healthy:
            names = ", ".join(served) if served else "model"
            st.success(f"Endpoint reachable on 127.0.0.1:{port} · {names}", icon="🟢")
        else:
            st.warning(
                f"No model endpoint on 127.0.0.1:{port}. Launched runs stay queued until a worker can reach "
                "vLLM, or until Hopper results arrive through the exchange or a ZIP import.",
                icon="⚪",
            )
        st.caption("Run locally: start the worker from the repository root:")
        st.code(common.worker_command(int(port)), language="bash")
        exchange = common.exchange_folder()
        if exchange:
            st.caption(f"🛰️ Hopper exchange clone found at `{exchange}`. Keep the watcher running so launches "
                       "go to Hopper and results come back:")
        else:
            st.caption("🛰️ Run on Hopper: start the exchange watcher (first time: add `--create`; see "
                       "team/Mann/HOPPER_EXCHANGE.md):")
        st.code(common.watch_command(), language="bash")

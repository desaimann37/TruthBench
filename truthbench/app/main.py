"""TruthBench Streamlit app.

Run from the repository root:

    streamlit run truthbench/app/main.py

Set TRUTHBENCH_DATA_DIR to the data directory the worker uses, or choose one
in the sidebar.
"""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402

from truthbench.app import common  # noqa: E402
from truthbench.app.sidebar import render_sidebar  # noqa: E402
from truthbench.app.views import compare, configure, export, review  # noqa: E402


st.set_page_config(page_title="TruthBench", page_icon="🔎", layout="wide")

pages = {
    "configure": st.Page(configure.render, title="Configure and run", icon="🚀", url_path="configure", default=True),
    "compare": st.Page(compare.render, title="Compare results", icon="📊", url_path="compare"),
    "review": st.Page(review.render, title="Review evidence", icon="🔍", url_path="review"),
    "export": st.Page(export.render, title="Export", icon="📦", url_path="export"),
}
common.PAGES.clear()
common.PAGES.update(pages)

current = st.navigation(list(pages.values()))
render_sidebar()
current.run()

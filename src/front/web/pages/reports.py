from pathlib import Path

import streamlit as st

from front.web.app_context import parse_date_range_selection, require_data
from front.web.auth import login_if_needed

login_if_needed()

services = require_data()
analytics = services.analytics
default_start = analytics.DEFAULT_OVERVIEW_START
default_end = analytics.DEFAULT_OVERVIEW_END

selected_range = st.session_state.get("global_date_range", [default_start, default_end])
start_date, end_date = parse_date_range_selection(
    selected_range, default_start, default_end
)

st.title("Reports")
st.caption(
    "Write charts, HTML dashboard, Markdown report and AI-ready tables to the `output/` folder."
)
st.caption(f"Date range: {start_date} to {end_date}")

top_n = st.number_input("Top N items to show", 5, 30, 10)

if st.button("Generate reports", type="primary", icon=":material/description:"):
    with st.spinner("Building reports..."):
        st.session_state["report_files"] = services.reports.generate(
            top_n=top_n,
            start=start_date,
            end=end_date,
        )

files: list[Path] = st.session_state.get("report_files", [])
if not files:
    st.info(
        "Generate reports to see download files and chart previews.",
        icon=":material/description:",
    )
else:
    charts = [f for f in files if f.suffix == ".png"]
    downloads = {
        "dashboard.html": "text/html",
        "report.md": "text/markdown",
        "overview.json": "application/json",
        "purchases_per_member.csv": "text/csv",
        "ai_member_features.csv": "text/csv",
        "ai_basket_item_matrix.csv": "text/csv",
    }
    st.subheader("Downloads")
    with st.container(horizontal=True):
        for f in files:
            if f.name in downloads:
                st.download_button(
                    f.name,
                    f.read_bytes(),
                    file_name=f.name,
                    mime=downloads[f.name],
                    on_click="ignore",
                    icon=":material/download:",
                )
    st.subheader("Charts")
    for left, right in zip(charts[::2], charts[1::2] + [None]):
        cols = st.columns(2)
        for col, chart in zip(cols, (left, right)):
            if chart:
                col.image(chart, alt=chart.stem.replace("_", " "))

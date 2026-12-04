"""Basket management web app. Run from the project root:

uv run streamlit run src/front/web/main.py
"""

from pathlib import Path

import streamlit as st

st.set_page_config(
    page_title="Basket management",
    page_icon=":material/shopping_basket:",
    layout="wide",
)

_PAGES = Path(__file__).resolve().parent / "pages"
pages = [
    st.Page(
        str(_PAGES / "upload.py"),
        title="Upload data",
        icon=":material/upload:",
        default=True,
    ),
    st.Page(
        str(_PAGES / "dashboard.py"), title="Dashboard", icon=":material/dashboard:"
    ),
    st.Page(
        str(_PAGES / "baskets.py"), title="Baskets", icon=":material/shopping_basket:"
    ),
    st.Page(str(_PAGES / "insights.py"), title="Item insights", icon=":material/hub:"),
    st.Page(
        str(_PAGES / "customers.py"),
        title="Customer insights",
        icon=":material/person:",
    ),
    st.Page(str(_PAGES / "reports.py"), title="Reports", icon=":material/description:"),
    st.Page(
        str(_PAGES / "sql_query.py"), title="SQL query", icon=":material/database:"
    ),
]
st.navigation(pages).run()

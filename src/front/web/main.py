"""Basket management web app. Run from the project root:

uv run streamlit run src/front/web/main.py
"""

from pathlib import Path

import streamlit as st

from front.web.app_context import get_services, parse_date_range_selection
from front.web.auth import current_role, current_staff, login_if_needed, logout_staff

st.set_page_config(
    page_title="Basket management",
    page_icon=":material/shopping_basket:",
    layout="wide",
)


def _render_global_sidebar() -> None:
    services = get_services()
    analytics = services.analytics
    default_start = analytics.DEFAULT_OVERVIEW_START
    default_end = analytics.DEFAULT_OVERVIEW_END
    staff_user = current_staff()
    staff_role = current_role() or "unknown"

    with st.sidebar:
        st.header("Session")
        st.caption(f"Signed in as `{staff_user}` (`{staff_role}`)")
        if st.button("Log out", icon=":material/logout:", width="stretch"):
            logout_staff()
            st.rerun()
        st.divider()
        st.header("Global filters")
        st.caption("Applied on dashboard, insights and reports pages.")
        date_selection = st.date_input(
            "Date range",
            [default_start, default_end],
            key="global_date_range",
        )
        st.slider(
            "Top N items",
            min_value=5,
            max_value=30,
            value=10,
            key="global_top_n",
        )
    start_date, end_date = parse_date_range_selection(
        date_selection, default_start, default_end
    )
    st.session_state["global_start_date"] = start_date
    st.session_state["global_end_date"] = end_date


def _render_login_page() -> None:
    login_if_needed()


if not current_staff():
    st.navigation(
        [st.Page(_render_login_page, title="Sign in", icon=":material/login:")],
        position="hidden",
    ).run()
    st.stop()


login_if_needed()
_render_global_sidebar()
staff_role = current_role() or "user"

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
if staff_role == "admin":
    pages.append(
        st.Page(
            str(_PAGES / "audit_log.py"),
            title="Audit log",
            icon=":material/history:",
        )
    )
st.navigation(pages, position="top").run()

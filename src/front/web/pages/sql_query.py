import sqlite3

import pandas as pd
import streamlit as st

from front.web.app_context import get_services
from front.web.auth import login_if_needed

login_if_needed()

services = get_services()

SQL_PRESETS: dict[str, str] = {
    "Top items": """SELECT i.name AS item, SUM(bi.quantity) AS units
FROM basket_items bi JOIN items i ON i.item_id = bi.item_id
GROUP BY i.item_id ORDER BY units DESC LIMIT 10""",
    "Repeat shoppers": """SELECT member_number, COUNT(*) AS baskets
FROM baskets
GROUP BY member_number
HAVING COUNT(*) > 1
ORDER BY baskets DESC, member_number
LIMIT 20""",
    "Monthly basket trend": """SELECT substr(purchase_date, 1, 7) AS month, COUNT(*) AS baskets
FROM baskets
GROUP BY month
ORDER BY month""",
}
DEFAULT_SQL_PRESET = "Top items"


def _apply_selected_preset() -> None:
    preset_name = str(st.session_state["sql_preset"])
    st.session_state["sql_query_text"] = SQL_PRESETS[preset_name]


st.session_state.setdefault("sql_preset", DEFAULT_SQL_PRESET)
st.session_state.setdefault("sql_query_text", SQL_PRESETS[DEFAULT_SQL_PRESET])

st.title("SQL query")
st.caption("Run read-only SQL against the basket database.")

with st.container(border=True):
    left, right = st.columns([3, 1])
    with left:
        st.selectbox("Preset query", list(SQL_PRESETS), key="sql_preset")
    with right:
        st.write("")
        st.write("")
        st.button(
            "Load preset",
            icon=":material/auto_awesome:",
            key="load_sql_preset",
            on_click=_apply_selected_preset,
            width="stretch",
        )
    st.caption("Pick a preset, load it, then edit the SQL if needed.")

with st.expander("Tables"):
    st.code(
        """members(member_number)
items(item_id, name)
baskets(basket_id, member_number, purchase_date)
basket_items(basket_id, item_id, quantity)""",
        language="text",
    )

with st.form("sql"):
    query = st.text_area(
        "Query",
        height=140,
        key="sql_query_text",
    )
    run = st.form_submit_button(
        "Run query", icon=":material/play_arrow:", type="primary"
    )

if run:
    try:
        result = services.db.query_readonly_df(query)
    except (sqlite3.Error, pd.errors.DatabaseError) as exc:
        st.error(str(exc), title="The query failed")
    else:
        st.caption(f"{len(result)} row(s)")
        if result.empty:
            st.info(
                "Query ran successfully but returned no rows.",
                icon=":material/filter_alt_off:",
            )
        else:
            st.dataframe(result, hide_index=True, alt="Query result")
            st.download_button(
                "Download CSV",
                result.to_csv(index=False),
                "query_result.csv",
                "text/csv",
                on_click="ignore",
                icon=":material/download:",
            )

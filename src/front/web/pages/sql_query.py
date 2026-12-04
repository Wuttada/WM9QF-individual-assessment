import sqlite3

import pandas as pd
import streamlit as st

from front.web.app_context import get_services

services = get_services()

st.title("SQL query")
st.caption("Run read-only SQL against the basket database.")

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
        value="""SELECT i.name AS item, SUM(bi.quantity) AS units
FROM basket_items bi JOIN items i ON i.item_id = bi.item_id
GROUP BY i.item_id ORDER BY units DESC LIMIT 10""",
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
        st.dataframe(result, hide_index=True, alt="Query result")
        st.download_button(
            "Download CSV",
            result.to_csv(index=False),
            "query_result.csv",
            "text/csv",
            on_click="ignore",
            icon=":material/download:",
        )

import streamlit as st

from front.web.app_context import require_data

services = require_data()
analytics = services.analytics

st.title("Dashboard")
top_n = st.number_input("Top N", 5, 30, 10)

o = analytics.overview()
with st.container(horizontal=True):
    st.metric("Records", f"{o['total_records']:,}", border=True)
    st.metric("Baskets", f"{o['baskets']:,}", border=True)
    st.metric("Members", f"{o['unique_members']:,}", border=True)
    st.metric("Items", f"{o['unique_items']:,}", border=True)
    st.metric("Units per basket", o["avg_units_per_basket"], border=True)
    st.metric("Baskets per member", o["avg_baskets_per_member"], border=True)
    st.metric(
        "Repeat shoppers",
        f"{analytics.repeat_purchase_rate():.0%}",
        border=True,
        help="Members who shopped on more than one date",
    )
st.caption(f"Purchases from {o['first_date']} to {o['last_date']}")

left, right = st.columns(2)
with left, st.container(border=True):
    st.subheader("Most purchased items")
    st.bar_chart(
        analytics.top_items(top_n),
        x="item",
        y="units",
        horizontal=True,
        sort="-units",
        alt="Bar chart of the most purchased items by units",
    )
with right, st.container(border=True):
    st.subheader("Least purchased items")
    st.bar_chart(
        analytics.least_items(top_n),
        x="item",
        y="units",
        horizontal=True,
        sort="units",
        alt="Bar chart of the least purchased items by units",
    )

with st.container(border=True):
    st.subheader("Baskets per month")
    st.line_chart(
        analytics.baskets_per_month(),
        x="month",
        y="baskets",
        alt="Line chart of baskets per month",
    )

left, right = st.columns(2)
with left, st.container(border=True):
    with st.container(
        horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"
    ):
        st.subheader("Baskets by weekday")
        st.metric(
            "Top basket",
            analytics.baskets_per_weekday().iloc[
                max(analytics.baskets_per_weekday()["baskets"].idxmax(), 0)
            ]["weekday"],
            width="content",
        )
    st.bar_chart(
        analytics.baskets_per_weekday(),
        x="weekday",
        y="baskets",
        sort=False,
        alt="Bar chart of baskets by day of the week",
    )
with right, st.container(border=True):
    with st.container(
        horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"
    ):
        st.subheader("Basket size")
        st.metric("Average size", o["avg_units_per_basket"], width="content")
    st.bar_chart(
        analytics.basket_size_distribution(),
        x="n_items",
        y="baskets",
        x_label="Distinct items in the basket",
        alt="Bar chart of how many baskets hold N items",
    )

left, right = st.columns(2)
with left, st.container(border=True):
    st.subheader("Most active members")
    st.dataframe(
        analytics.most_active_members(top_n), hide_index=True, alt="Most active members"
    )
with right, st.container(border=True):
    st.subheader("Items members buy again")
    st.dataframe(
        analytics.repeat_items(top_n),
        hide_index=True,
        alt="Items with the highest repeat share",
    )

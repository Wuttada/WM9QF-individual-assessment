import streamlit as st

from front.web.app_context import require_data

services = require_data()
analytics = services.analytics
o = analytics.overview()
default_start = analytics.DEFAULT_OVERVIEW_START
default_end = analytics.DEFAULT_OVERVIEW_END

st.title("Dashboard")
st.subheader("All-time Overview")
st.caption(f"From {o['first_date']} to {o['last_date']}")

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

with st.container(border=True):
    st.subheader("Baskets per month")
    monthly_baskets = analytics.baskets_per_month()
    if monthly_baskets.empty:
        st.info(
            "No baskets in the selected date range.", icon=":material/filter_alt_off:"
        )
    else:
        st.line_chart(
            monthly_baskets,
            x="month",
            y="baskets",
            alt="Line chart of baskets per month",
        )

st.subheader("Summary by date")
top_n = st.number_input("Top N items to show", 5, 30, 10)
date_selection = st.date_input("Date range", [default_start, default_end])

if isinstance(date_selection, (tuple, list)):
    if len(date_selection) == 2:
        start_date, end_date = date_selection
    elif len(date_selection) == 1:
        start_date = end_date = date_selection[0]
    else:
        start_date = end_date = default_start
else:
    start_date = end_date = date_selection

if start_date > end_date:
    start_date, end_date = end_date, start_date

st.caption(f"Purchases from {start_date} to {end_date}")

filtered = analytics.filter_date(start_date, end_date)
weekday_baskets = filtered.baskets_per_weekday()

left, right = st.columns(2)
with left, st.container(border=True):
    st.subheader("Most purchased items")
    top_items = filtered.top_items(top_n)
    if top_items.empty:
        st.info(
            "No items in the selected date range.", icon=":material/filter_alt_off:"
        )
    else:
        st.bar_chart(
            top_items,
            x="item",
            y="units",
            horizontal=True,
            sort="-units",
            alt="Bar chart of the most purchased items by units",
        )
with right, st.container(border=True):
    st.subheader("Least purchased items")
    least_items = filtered.least_items(top_n)
    if least_items.empty:
        st.info(
            "No items in the selected date range.", icon=":material/filter_alt_off:"
        )
    else:
        st.bar_chart(
            least_items,
            x="item",
            y="units",
            horizontal=True,
            sort="units",
            alt="Bar chart of the least purchased items by units",
        )

left, right = st.columns(2)
with left, st.container(border=True):
    with st.container(
        horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"
    ):
        st.subheader("Baskets by weekday")
        top_weekday = "N/A"
        if not weekday_baskets.empty:
            top_weekday = weekday_baskets.iloc[weekday_baskets["baskets"].idxmax()][
                "weekday"
            ]
        st.metric(
            "Top basket",
            top_weekday,
            width="content",
        )
    st.bar_chart(
        weekday_baskets,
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
        filtered.basket_size_distribution(),
        x="n_items",
        y="baskets",
        x_label="Distinct items in the basket",
        alt="Bar chart of how many baskets hold N items",
    )

left, right = st.columns(2)
with left, st.container(border=True):
    st.subheader("Most active members")
    st.dataframe(
        filtered.most_active_members(top_n).rename(
            columns={
                "member_number": "Member number",
                "baskets": "Items brought",
                "units": "Member ID",
                "distinct_items": "Distinct items brought",
            }
        ),
        hide_index=True,
        alt="Most active members",
    )
with right, st.container(border=True):
    st.subheader("Items members buy again")
    st.dataframe(
        filtered.repeat_items(top_n).rename(
            columns={
                "item": "Item",
                "baskets": "Items brought",
                "repeat_share": "Member ID",
            }
        ),
        hide_index=True,
        alt="Items with the highest repeat share",
    )

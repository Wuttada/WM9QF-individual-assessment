from datetime import timedelta

import streamlit as st

from front.web.app_context import parse_date_range_selection, require_data
from front.web.auth import login_if_needed

login_if_needed()

services = require_data()
analytics = services.analytics
default_start = analytics.DEFAULT_OVERVIEW_START
default_end = analytics.DEFAULT_OVERVIEW_END


def _delta_value(current: int | float, previous: int | float) -> str:
    if not previous:
        return "—"
    return f"{((current - previous) / previous):+.1%}"


st.title("Dashboard")
top_n = int(st.session_state.get("global_top_n", 10))
selected_range = st.session_state.get("global_date_range", [default_start, default_end])
start_date, end_date = parse_date_range_selection(
    selected_range, default_start, default_end
)

st.caption(f"Purchases from {start_date} to {end_date} · Top {top_n} items")

filtered = analytics.filter_date(start_date, end_date)
overview = filtered.overview()
weekday_baskets = filtered.baskets_per_weekday()
top_items = filtered.top_items(top_n)
least_items = filtered.least_items(top_n)
repeat_items = filtered.repeat_items(top_n)

period_days = max((end_date - start_date).days + 1, 1)
previous_end = start_date - timedelta(days=1)
previous_start = previous_end - timedelta(days=period_days - 1)
previous = analytics.overview(previous_start, previous_end)
previous_repeat = analytics.filter_date(
    previous_start, previous_end
).repeat_purchase_rate()

hero = st.columns(5)
hero[0].metric(
    "Records",
    f"{overview['total_records']:,}",
    delta=_delta_value(overview["total_records"], previous["total_records"]),
    border=True,
)
hero[1].metric(
    "Baskets",
    f"{overview['baskets']:,}",
    delta=_delta_value(overview["baskets"], previous["baskets"]),
    border=True,
)
hero[2].metric(
    "Members",
    f"{overview['unique_members']:,}",
    delta=_delta_value(overview["unique_members"], previous["unique_members"]),
    border=True,
)
hero[3].metric(
    "Items",
    f"{overview['unique_items']:,}",
    delta=_delta_value(overview["unique_items"], previous["unique_items"]),
    border=True,
)
hero[4].metric(
    "Repeat shoppers",
    f"{filtered.repeat_purchase_rate():.0%}",
    delta=_delta_value(filtered.repeat_purchase_rate(), previous_repeat),
    border=True,
    help="Members who shopped on more than one date",
)

top_weekday = "N/A"
if not weekday_baskets.empty:
    top_weekday = weekday_baskets.iloc[weekday_baskets["baskets"].idxmax()]["weekday"]

spotlight_item = "N/A"
spotlight_units = 0
if not top_items.empty:
    spotlight_item = str(top_items.iloc[0]["item"])
    spotlight_units = int(top_items.iloc[0]["units"])

repeat_item = "N/A"
repeat_share = 0.0
if not repeat_items.empty:
    repeat_item = str(repeat_items.iloc[0]["item"])
    repeat_share = float(repeat_items.iloc[0]["repeat_share"])

callout_a, callout_b, callout_c = st.columns(3)
with callout_a, st.container(border=True):
    st.caption("Spotlight item")
    st.metric("Top purchased", spotlight_item, border=False)
    st.caption(f"{spotlight_units:,} units in selected range")
with callout_b, st.container(border=True):
    st.caption("Shopping rhythm")
    st.metric("Most active weekday", top_weekday, border=False)
    st.caption("Based on basket counts by weekday")
with callout_c, st.container(border=True):
    st.caption("Loyalty signal")
    st.metric("Most repeated item", repeat_item, border=False)
    st.caption(f"Repeat share: {repeat_share:.0%}")

with st.container(border=True):
    st.subheader("Baskets per month")
    monthly_baskets = filtered.baskets_per_month()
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

left, right = st.columns(2)
with left, st.container(border=True):
    st.subheader("Most purchased items")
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
        st.metric("Average size", overview["avg_units_per_basket"], width="content")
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
                "baskets": "Baskets",
                "units": "Units",
                "distinct_items": "Distinct items",
            }
        ),
        hide_index=True,
        alt="Most active members",
    )
with right, st.container(border=True):
    st.subheader("Items members buy again")
    st.dataframe(
        repeat_items.rename(
            columns={
                "item": "Item",
                "buyers": "Buyers",
                "repeat_share": "Repeat share",
            }
        ),
        hide_index=True,
        alt="Items with the highest repeat share",
    )

import pandas as pd
import streamlit as st

from front.web.app_context import require_data
from front.web.insights_helpers import (
    co_purchase_state_message,
    data_version_from_overview,
    item_pair_kpis,
    item_pairs_table,
    lift_graph_figure_or_none,
    lift_strength_label,
    network_state_message,
    pair_rules_state_message,
    recommendation_state_message,
    selected_items_key,
)

services = require_data()
algorithms = services.algorithms
analytics = services.analytics


def _data_version() -> tuple[int, int, str | None]:
    overview = analytics.overview()
    return data_version_from_overview(overview)


@st.cache_data(show_spinner=False)
def _cached_rules(
    min_support: float,
    start_date: str,
    end_date: str,
    data_version: tuple[int, int, str | None],
):
    _ = data_version
    return algorithms.association_rules(
        max_len=2,
        min_support=min_support,
        start=start_date,
        end=end_date,
    )


@st.cache_data(show_spinner=False)
def _cached_items(data_version: tuple[int, int, str | None]) -> list[str]:
    _ = data_version
    return analytics.item_names()


@st.cache_data(show_spinner=False)
def _cached_bought_together(
    item: str,
    k: int,
    start_date: str,
    end_date: str,
    data_version: tuple[int, int, str | None],
) -> list[tuple[str, int]]:
    _ = data_version
    return algorithms.bought_together(item, k, start=start_date, end=end_date)


@st.cache_data(show_spinner=False)
def _cached_lift_graph(
    min_support: float,
    start_date: str,
    end_date: str,
    data_version: tuple[int, int, str | None],
):
    _ = data_version
    rules = _cached_rules(min_support, start_date, end_date, data_version)
    return lift_graph_figure_or_none(rules)


@st.cache_data(show_spinner=False)
def _cached_recommendations(
    chosen: tuple[str, ...],
    start_date: str,
    end_date: str,
    data_version: tuple[int, int, str | None],
) -> pd.DataFrame:
    _ = data_version
    return algorithms.recommend(chosen, 8, start=start_date, end=end_date).round(3)


data_version = _data_version()


st.title("Item insights")
st.caption(
    "Which items are bought together, and what to suggest for a basket. "
    "Lift above 1 means the pair is bought together more often than chance."
)

date_selection = st.date_input("Date range", ["2024-01-01", "2025-12-31"])
if isinstance(date_selection, (tuple, list)):
    if len(date_selection) == 2:
        start_date, end_date = date_selection
    elif len(date_selection) == 1:
        start_date = end_date = date_selection[0]
    else:
        start_date = end_date = "2024-01-01"
else:
    start_date = end_date = date_selection

if start_date > end_date:
    start_date, end_date = end_date, start_date

start_date_str = str(start_date)
end_date_str = str(end_date)
st.caption(f"Showing insights from {start_date_str} to {end_date_str}")

with st.container(border=True):
    st.subheader("Items bought together")
    st.caption(
        "Review top single-item pairs, ranked by lift. "
        "Use a lower support to surface rarer associations."
    )
    min_support = st.select_slider(
        "Minimum support (share of baskets containing the pair)",
        options=[0.0005, 0.001, 0.002, 0.005, 0.01],
        value=0.001,
        key="insights_min_support",
    )
    rules = _cached_rules(min_support, start_date_str, end_date_str, data_version)
    pair_count, item_count, top_lift = item_pair_kpis(rules)
    kpi_a, kpi_b, kpi_c = st.columns(3)
    kpi_a.metric("Pair rules", pair_count)
    kpi_b.metric("Items in pairs", item_count)
    kpi_c.metric("Top lift", "—" if top_lift is None else f"{top_lift:.2f}")
    with st.expander("Advanced metrics and lift guide"):
        st.caption(
            "Lift compares observed co-purchase frequency against random chance. "
            "Values above 1 indicate positive association."
        )
        st.write(f"Current top-lift interpretation: {lift_strength_label(top_lift)}")
        st.caption(
            "Tip: lower minimum support to surface rarer but potentially stronger pairs."
        )

    pairs = item_pairs_table(rules, limit=20)
    pair_hint = pair_rules_state_message(rules, pairs)
    if pair_hint:
        st.info(
            pair_hint,
            icon=":material/filter_alt_off:",
        )
    else:
        st.dataframe(
            pairs,
            hide_index=True,
            alt="Item pairs ranked by lift",
        )

left, right = st.columns(2)
items = _cached_items(data_version)
with left, st.container(border=True):
    st.subheader("Recommend for a basket")
    st.caption("Select one or more items to get recommendation candidates.")
    chosen = st.multiselect(
        "Items already in the basket",
        items,
        disabled=not items,
        key="insights_selected_basket_items",
    )
    if chosen:
        selected_items = selected_items_key(chosen)
        recommendations = _cached_recommendations(
            selected_items, start_date_str, end_date_str, data_version
        )
        st.dataframe(
            recommendations,
            hide_index=True,
            alt="Recommended items with confidence and lift",
        )
    recommendation_hint = recommendation_state_message(items, chosen)
    if recommendation_hint:
        st.caption(recommendation_hint)
with right, st.container(border=True):
    st.subheader("Bought with this item")
    st.caption("Choose a single item to see its most frequent companions.")
    item = st.selectbox(
        "Item",
        items,
        index=None,
        placeholder="Choose an item",
        disabled=not items,
        key="insights_selected_item",
    )
    if item:
        st.bar_chart(
            [
                {"item": n, "baskets": c}
                for n, c in _cached_bought_together(
                    item, 10, start_date_str, end_date_str, data_version
                )
            ],
            x="item",
            y="baskets",
            horizontal=True,
            sort="-baskets",
            alt=f"Items most often bought together with {item}",
        )
    co_purchase_hint = co_purchase_state_message(items, item)
    if co_purchase_hint:
        st.caption(co_purchase_hint)

with st.container(border=True):
    st.subheader("Association network")
    st.caption("Visual network of item pairs where lift is at least 1.")
    graph = _cached_lift_graph(min_support, start_date_str, end_date_str, data_version)
    network_hint = network_state_message(rules, graph)
    if network_hint:
        st.info(
            network_hint,
            icon=":material/hub:",
        )
    else:
        st.plotly_chart(graph, config={"scrollZoom": False})

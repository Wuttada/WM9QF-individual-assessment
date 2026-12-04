import pandas as pd
import streamlit as st

from front.web.app_context import require_data
from front.web.insights_helpers import (
    data_version_from_overview,
    item_pairs_table,
    lift_graph_figure_or_none,
    selected_items_key,
)

services = require_data()
algorithms = services.algorithms
analytics = services.analytics


def _data_version() -> tuple[int, int, str | None]:
    overview = analytics.overview()
    return data_version_from_overview(overview)


@st.cache_data(show_spinner=False)
def _cached_rules(min_support: float, data_version: tuple[int, int, str | None]):
    _ = data_version
    return algorithms.association_rules(max_len=2, min_support=min_support)


@st.cache_data(show_spinner=False)
def _cached_items(data_version: tuple[int, int, str | None]) -> list[str]:
    _ = data_version
    return analytics.item_names()


@st.cache_data(show_spinner=False)
def _cached_bought_together(
    item: str, k: int, data_version: tuple[int, int, str | None]
) -> list[tuple[str, int]]:
    _ = data_version
    return algorithms.bought_together(item, k)


@st.cache_data(show_spinner=False)
def _cached_lift_graph(min_support: float, data_version: tuple[int, int, str | None]):
    _ = data_version
    rules = _cached_rules(min_support, data_version)
    return lift_graph_figure_or_none(rules)


@st.cache_data(show_spinner=False)
def _cached_recommendations(
    chosen: tuple[str, ...], data_version: tuple[int, int, str | None]
) -> pd.DataFrame:
    _ = data_version
    return algorithms.recommend(chosen, 8).round(3)


data_version = _data_version()


st.title("Item insights")
st.caption(
    "Which items are bought together, and what to suggest for a basket. "
    "Lift above 1 means the pair is bought together more often than chance."
)

with st.container(border=True):
    st.subheader("Items bought together")
    min_support = st.select_slider(
        "Minimum support (share of baskets containing the pair)",
        options=[0.0005, 0.001, 0.002, 0.005, 0.01],
        value=0.001,
    )
    rules = _cached_rules(min_support, data_version)
    pairs = item_pairs_table(rules, limit=20)
    if pairs.empty:
        st.info(
            "No item pairs match this support threshold. Try a lower minimum support.",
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
    chosen = st.multiselect("Items already in the basket", items, disabled=not items)
    if chosen:
        selected_items = selected_items_key(chosen)
        recommendations = _cached_recommendations(selected_items, data_version)
        st.dataframe(
            recommendations,
            hide_index=True,
            alt="Recommended items with confidence and lift",
        )
    elif not items:
        st.caption("No items available yet.")
with right, st.container(border=True):
    st.subheader("Bought with this item")
    item = st.selectbox(
        "Item",
        items,
        index=None,
        placeholder="Choose an item",
        disabled=not items,
    )
    if item:
        st.bar_chart(
            [
                {"item": n, "baskets": c}
                for n, c in _cached_bought_together(item, 10, data_version)
            ],
            x="item",
            y="baskets",
            horizontal=True,
            sort="-baskets",
            alt=f"Items most often bought together with {item}",
        )
    elif not items:
        st.caption("No items available yet.")

with st.container(border=True):
    graph = _cached_lift_graph(min_support, data_version)
    if graph is None:
        st.info(
            "No network to draw for this support threshold. Try a lower minimum support.",
            icon=":material/hub:",
        )
    else:
        st.plotly_chart(graph, config={"scrollZoom": False})

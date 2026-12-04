import streamlit as st

from front.web.app_context import require_data

services = require_data()
algorithms = services.algorithms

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
    rules = algorithms.association_rules(max_len=2, min_support=min_support)
    pairs = (
        rules[rules.antecedent < rules.consequent]
        .head(20)
        .assign(
            item_a=lambda d: d.antecedent.str[0], item_b=lambda d: d.consequent.str[0]
        )
    )
    st.dataframe(
        pairs[["item_a", "item_b", "support", "confidence", "lift"]],
        hide_index=True,
        alt="Item pairs ranked by lift",
    )

left, right = st.columns(2)
items = services.analytics.item_names()
with left, st.container(border=True):
    st.subheader("Recommend for a basket")
    chosen = st.multiselect("Items already in the basket", items)
    if chosen:
        st.dataframe(
            algorithms.recommend(chosen, 8).round(3),
            hide_index=True,
            alt="Recommended items with confidence and lift",
        )
with right, st.container(border=True):
    st.subheader("Bought with this item")
    item = st.selectbox("Item", items, index=None, placeholder="Choose an item")
    if item:
        st.bar_chart(
            [
                {"item": n, "baskets": c}
                for n, c in algorithms.bought_together(item, 10)
            ],
            x="item",
            y="baskets",
            horizontal=True,
            sort="-baskets",
            alt=f"Items most often bought together with {item}",
        )

with st.container(border=True):
    st.plotly_chart(
        algorithms.basket_lift_graph_networks(min_support=min_support),
        config={"scrollZoom": False},
    )

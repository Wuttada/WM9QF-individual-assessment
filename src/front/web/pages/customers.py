import streamlit as st

from front.web.app_context import require_data

services = require_data()
analytics = services.analytics
members = analytics.member_numbers()

st.title("Customers insights")
st.caption("Inspect a member's buying profile, recency, and favourite item.")

with st.container(border=True):
    st.subheader("Customers profile")
    st.write("Summary of customer profiles.")
    member = st.selectbox(
        "Member number",
        members,
        index=None,
        placeholder="Any member",
        filter_mode="prefix",
        key="customers_member",
    )
    if member is not None:
        profile = analytics.member_profile(member)
        if profile is None:
            st.info("No purchases found for this member.", icon=":material/info:")
        else:
            left, right = st.columns(2)
            with left:
                st.metric("Baskets", int(profile["baskets"]))
                st.metric("Units", int(profile["units"]))
                st.metric("Distinct items", int(profile["distinct_items"]))
            with right:
                st.metric("Average units per basket", profile["avg_units_per_basket"])
                st.metric(
                    "Days since last purchase", int(profile["days_since_last_purchase"])
                )
                st.metric("Favourite item", str(profile["favourite_item"] or "-"))

            st.subheader("Transactions")
            transactions = analytics.member_transactions(member)
            baskets = (
                transactions.groupby(["purchase_date", "basket_id"], as_index=False)
                .agg(
                    total_units=("quantity", "sum"),
                    distinct_items=("item", "nunique"),
                    items=("item", lambda value: ", ".join(sorted(value.unique()))),
                )
                .sort_values(["purchase_date", "basket_id"], ascending=[False, False])
            )
            st.dataframe(
                baskets,
                hide_index=True,
                alt=f"Basket transactions for member {member}",
            )

            st.caption("Expand a basket to view item-level details.")
            for basket in baskets.itertuples(index=False):
                lines = transactions[
                    (transactions["purchase_date"] == basket.purchase_date)
                    & (transactions["basket_id"] == basket.basket_id)
                ][["item", "quantity"]]
                with st.expander(
                    f"{basket.purchase_date} · Basket {basket.basket_id} · {int(basket.total_units)} units"
                ):
                    st.dataframe(
                        lines,
                        hide_index=True,
                        alt=(
                            f"Line items for basket {basket.basket_id} of member {member}"
                        ),
                    )

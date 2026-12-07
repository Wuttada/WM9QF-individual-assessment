import streamlit as st

from front.web.app_context import require_data
from front.web.auth import login_if_needed

login_if_needed()

services = require_data()
analytics = services.analytics
members = analytics.member_numbers()

st.title("Customer insights")
st.caption("Inspect a member's buying profile, recency, and favourite item.")

with st.container(border=True):
    st.subheader("Customer profile")
    st.caption("Select a member to review profile metrics and basket history.")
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
            st.info(
                "No purchases found for this member.",
                icon=":material/filter_alt_off:",
            )
        else:
            kpi_a, kpi_b, kpi_c = st.columns(3)
            kpi_a.metric("Baskets", int(profile["baskets"]), border=True)
            kpi_a.metric("Units", int(profile["units"]), border=True)
            kpi_b.metric("Distinct items", int(profile["distinct_items"]), border=True)
            kpi_b.metric(
                "Average units per basket", profile["avg_units_per_basket"], border=True
            )
            kpi_c.metric(
                "Days since last purchase",
                int(profile["days_since_last_purchase"]),
                border=True,
            )
            kpi_c.metric(
                "Favourite item", str(profile["favourite_item"] or "-"), border=True
            )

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
            most_recent = baskets.iloc[0]
            st.caption(
                "Most recent basket: "
                f"{most_recent['purchase_date']} · {int(most_recent['total_units'])} units · "
                f"{int(most_recent['distinct_items'])} distinct items"
            )
            st.dataframe(
                baskets.rename(
                    columns={
                        "purchase_date": "Purchase date",
                        "basket_id": "Basket ID",
                        "total_units": "Total units",
                        "distinct_items": "Distinct items",
                        "items": "Items",
                    }
                ),
                hide_index=True,
                column_config={
                    "Total units": st.column_config.NumberColumn(format="%d"),
                    "Distinct items": st.column_config.NumberColumn(format="%d"),
                },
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
                        lines.sort_values(
                            ["quantity", "item"], ascending=[False, True]
                        ),
                        hide_index=True,
                        column_config={
                            "quantity": st.column_config.NumberColumn(
                                "Quantity", format="%d"
                            )
                        },
                        alt=(
                            f"Line items for basket {basket.basket_id} of member {member}"
                        ),
                    )

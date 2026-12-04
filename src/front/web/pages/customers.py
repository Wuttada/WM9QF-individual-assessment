import streamlit as st

from front.web.app_context import require_data

services = require_data()
analytics = services.analytics
members = analytics.member_numbers()

st.title("Customers insights")
st.caption(
    "Which items are bought together, and what to suggest for a basket. "
    "Lift above 1 means the pair is bought together more often than chance."
)

with st.container(border=True):
    st.subheader("Customers profile")
    st.write("Summary of customer profiles.")
    member = st.selectbox(
        "Member number",
        members,
        index=None,
        placeholder="Any member",
        filter_mode="prefix",
        key="search_member",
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

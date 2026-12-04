from datetime import date

import streamlit as st

from domain.models import BasketError, SearchCriteria
from front.web.app_context import (
    ITEM_EDITOR_CONFIG,
    basket_items_frame,
    baskets_to_frame,
    items_from_editor,
    require_data,
)

services = require_data()
baskets = services.baskets
members = services.analytics.member_numbers()

st.title("Baskets")
search_tab, add_tab, edit_tab = st.tabs(["Search", "Add", "Edit or delete"])

with search_tab:
    with st.form("search"):
        with st.container(horizontal=True, vertical_alignment="bottom"):
            member = st.selectbox(
                "Member number",
                members,
                index=None,
                placeholder="Any member",
                filter_mode="prefix",
                key="search_member",
            )
            item = st.text_input("Item contains", placeholder="e.g. yogurt")
            dates = st.date_input("Date range", value=[], format="YYYY-MM-DD")
            limit = st.number_input(
                "Max baskets", min_value=1, max_value=1000, value=50
            )
        submitted = st.form_submit_button(
            "Search", icon=":material/search:", type="primary"
        )
    if submitted:
        start, end = (list(dates) + [None, None])[:2] if dates else (None, None)
        found = baskets.search(
            SearchCriteria(member, item or None, start, end or start), int(limit)
        )
        st.caption(f"{len(found)} basket(s)")
        st.dataframe(
            baskets_to_frame(found), hide_index=True, alt="Baskets matching the search"
        )

with add_tab:
    with st.form("add", clear_on_submit=True):
        with st.container(horizontal=True, vertical_alignment="bottom"):
            new_member = st.selectbox(
                "Member number",
                members,
                index=None,
                filter_mode="prefix",
                accept_new_options=True,
                placeholder="Choose, or type a new member",
                help="Pick an existing member or type a new number",
                key="add_member",
            )
            new_date = st.date_input(
                "Purchase date", value=date.today(), format="YYYY-MM-DD"
            )
        new_items = st.data_editor(
            basket_items_frame(),
            num_rows="dynamic",
            column_config=ITEM_EDITOR_CONFIG,
            hide_index=True,
            key="add_items",
            alt="Items in the new basket",
        )
        add_clicked = st.form_submit_button(
            "Add basket", icon=":material/add:", type="primary"
        )
    if add_clicked:
        try:
            if new_member is None or not str(new_member).strip().isdigit():
                raise ValueError(
                    "choose a member, or type a member number (digits only)"
                )
            created = baskets.add(
                int(new_member), new_date, items_from_editor(new_items)
            )
        except (BasketError, ValueError) as exc:
            st.error(str(exc), title="Could not add the basket")
        else:
            st.success(f"Basket `{created.basket_id}` created.")

with edit_tab:
    with st.container(horizontal=True, vertical_alignment="bottom"):
        edit_member = st.selectbox(
            "Member number",
            members,
            index=None,
            filter_mode="prefix",
            placeholder="Choose a member",
            key="edit_member",
        )
        member_baskets = (
            {
                b.basket_id: b
                for b in baskets.search(SearchCriteria(edit_member), limit=None)
            }
            if edit_member is not None
            else {}
        )
        basket_id = st.selectbox(
            "Purchase date",
            list(member_baskets),
            index=None,
            key=f"edit_basket_{edit_member}",
            format_func=lambda i: (
                f"{member_baskets[i].purchase_date}  ({len(member_baskets[i].items)} items)"
            ),
            placeholder="Choose a date" if member_baskets else "Choose a member first",
            disabled=not member_baskets,
        )
    if basket_id:
        current = member_baskets[basket_id]
        st.caption(
            "Member and date identify a basket, so to change them add a new basket."
        )
        edited = st.data_editor(
            basket_items_frame(current),
            num_rows="dynamic",
            column_config=ITEM_EDITOR_CONFIG,
            hide_index=True,
            key=f"edit_{basket_id}",
            alt="Items in the basket",
        )
        with st.container(horizontal=True, vertical_alignment="bottom"):
            save = st.button("Save changes", icon=":material/save:", type="primary")
            confirm = st.checkbox("Confirm delete", key=f"confirm_{basket_id}")
            delete = st.button(
                "Delete basket", icon=":material/delete:", disabled=not confirm
            )
        try:
            if save:
                baskets.update(basket_id, items_from_editor(edited))
                st.success("Basket updated.")
            if delete:
                baskets.delete(basket_id)
                st.toast(f"Basket {basket_id} deleted.", icon=":material/delete:")
                st.rerun()  # refresh the date list
        except (BasketError, ValueError) as exc:
            st.error(str(exc), title="Could not change the basket")

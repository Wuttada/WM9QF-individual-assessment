from datetime import date

import streamlit as st

from domain.models import BasketError, SearchCriteria
from front.web.app_context import (
    basket_items_frame,
    baskets_to_frame,
    items_from_editor,
    require_data,
)
from front.web.auth import current_staff, login_if_needed

login_if_needed()

services = require_data()
baskets = services.baskets
members = services.analytics.member_numbers()
items = services.analytics.item_names()


def item_editor_config(allow_new_items: bool) -> dict[str, st.column_config.Column]:
    item_column: st.column_config.Column
    if allow_new_items:
        item_column = st.column_config.TextColumn(
            "Item",
            required=True,
            help="Type a new item name, or reuse an existing one",
        )
    else:
        item_column = st.column_config.SelectboxColumn(
            "Item",
            options=items,
            required=True,
            help="Pick from existing items",
        )
    return {
        "item": item_column,
        "quantity": st.column_config.NumberColumn(
            "Quantity", min_value=1, step=1, default=1, required=True
        ),
    }


st.title("Baskets")
st.caption("Search, add, update, or remove baskets and their line items.")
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
            item = st.selectbox(
                "Item",
                items,
                index=None,
                placeholder="Any item",
                filter_mode="prefix",
                key="search_item",
            )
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
        if not found:
            st.info(
                "No baskets match this filter. Try widening the date range or removing item filters.",
                icon=":material/filter_alt_off:",
            )
        else:
            st.caption(f"{len(found)} basket(s)")
            st.dataframe(
                baskets_to_frame(found),
                hide_index=True,
                alt="Baskets matching the search",
            )

with add_tab:
    allow_new_items = st.toggle(
        "Allow new item names",
        value=True,
        help="On: type a new item name. Off: pick from existing items only.",
        key="allow_new_items",
    )
    with st.form("add", clear_on_submit=True):
        with st.container(horizontal=True, vertical_alignment="bottom"):
            new_member = st.selectbox(
                "Member number",
                members,
                index=None,
                filter_mode="prefix",
                placeholder="Choose a member",
                help="Select an existing member number",
                key="add_member",
            )
            new_date = st.date_input(
                "Purchase date", value=date.today(), format="YYYY-MM-DD"
            )
        new_items = st.data_editor(
            basket_items_frame(),
            num_rows="dynamic",
            column_config=item_editor_config(allow_new_items),
            hide_index=True,
            key="add_items",
            alt="Items in the new basket",
        )
        add_clicked = st.form_submit_button(
            "Add basket", icon=":material/add:", type="primary"
        )
    if add_clicked:
        try:
            if new_member is None:
                raise ValueError("choose a member number")
            created = baskets.add(
                int(new_member), new_date, items_from_editor(new_items)
            )
        except (BasketError, ValueError) as exc:
            st.error(str(exc), title="Could not add the basket")
        else:
            st.success(f"Basket `{created.basket_id}` created.")

with edit_tab:
    st.caption(
        "Select a member and purchase date to update basket lines or delete the basket."
    )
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
    if edit_member is not None and not member_baskets:
        st.info(
            "No baskets found for this member.",
            icon=":material/filter_alt_off:",
        )
    if basket_id:
        current = member_baskets[basket_id]
        st.caption(
            "Member and date identify a basket, so to change them add a new basket."
        )
        edited = st.data_editor(
            basket_items_frame(current),
            num_rows="dynamic",
            column_config=item_editor_config(allow_new_items),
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
                services.logger.info(
                    "web_update_basket",
                    username=current_staff() or "unknown",
                    basket_id=basket_id,
                )
                st.success("Basket updated.")
            if delete:
                baskets.delete(basket_id)
                services.logger.info(
                    "web_delete_basket",
                    username=current_staff() or "unknown",
                    basket_id=basket_id,
                )
                st.toast(f"Basket {basket_id} deleted.", icon=":material/delete:")
                st.rerun()  # refresh the date list
        except (BasketError, ValueError) as exc:
            attempted_action = "update" if save else "delete" if delete else "unknown"
            services.logger.error(
                "web_basket_change_failed",
                username=current_staff() or "unknown",
                basket_id=basket_id,
                action=attempted_action,
                error=str(exc),
            )
            st.error(str(exc), title="Could not change the basket")

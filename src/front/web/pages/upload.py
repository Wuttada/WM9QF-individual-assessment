import pandas as pd
import streamlit as st

from domain.models import BasketError
from front.web.app_context import SAMPLE_CSV, get_services
from front.web.auth import current_staff, login_if_needed

login_if_needed()

services = get_services()

st.title("Upload data")
st.caption(
    "Load a supermarket CSV with the columns `Member_number`, `Date` (dd-mm-yyyy) and `itemDescription`. "
    "It is cleaned, validated and stored in the SQLite database used by the other pages."
)

uploaded = st.file_uploader("CSV file", type="csv")

with st.container(horizontal=True, vertical_alignment="bottom"):
    policy = st.segmented_control(
        "Repeated member-date-item rows",
        ["quantity", "drop"],
        format_func={
            "quantity": "Merge into quantity",
            "drop": "Drop as duplicates",
        }.get,
        default="quantity",
        required=True,
        help="The file has no quantity column, so a repeated row is either a double entry or two units bought.",
    )
    reset = st.toggle(
        "Replace existing data",
        value=True,
        help="Off = add to what is already in the database.",
    )

if uploaded is not None:
    try:
        st.caption("Preview of the uploaded file")
        st.dataframe(
            pd.read_csv(uploaded, nrows=5, dtype=str),
            hide_index=True,
            alt="First rows of the uploaded CSV",
        )
    except (pd.errors.ParserError, pd.errors.EmptyDataError, UnicodeDecodeError) as exc:
        st.error(str(exc), title="This is not a readable CSV file")

load_uploaded = load_sample = False
with st.container(horizontal=True):
    load_uploaded = st.button(
        "Load uploaded file",
        type="primary",
        icon=":material/database_upload:",
        disabled=uploaded is None,
    )
    load_sample = st.button("Load bundled sample dataset", icon=":material/dataset:")

if load_uploaded or load_sample:
    staff_user = current_staff() or "unknown"
    upload_source = "uploaded_file" if load_uploaded else "sample_dataset"
    try:
        with st.spinner("Cleaning and loading..."):
            result = services.pipeline(
                uploaded if load_uploaded else SAMPLE_CSV, policy
            ).run(reset=reset)
    except (BasketError, ValueError, FileNotFoundError) as exc:
        services.logger.error(
            "web_upload_failed",
            username=staff_user,
            source=upload_source,
            reset=reset,
            duplicate_policy=policy,
            error=str(exc),
        )
        st.error(str(exc), title="Could not load the data")
    else:
        db, cleaning = result.database, result.cleaning
        services.logger.info(
            "web_upload",
            username=staff_user,
            source=upload_source,
            reset=reset,
            duplicate_policy=policy,
            rows_kept=cleaning.rows_out,
            baskets=db.baskets,
        )
        st.success(
            "The data is in the database. Explore it from the sidebar.", title="Loaded"
        )
        with st.container(horizontal=True):
            st.metric("Rows read", f"{cleaning.rows_in:,}", border=True)
            st.metric("Line items kept", f"{cleaning.rows_out:,}", border=True)
            st.metric("Baskets", f"{db.baskets:,}", border=True)
            st.metric("Members", f"{db.members:,}", border=True)
            st.metric("Items", f"{db.items:,}", border=True)
        if cleaning.issues:
            st.subheader("What the cleaning changed")
            st.table(pd.Series(cleaning.issues, name="rows").rename_axis("issue"))


st.divider()
st.subheader("Clear the database")
n_baskets = services.analytics.overview()["baskets"]


@st.dialog("Clear the database?")
def confirm_clear() -> None:
    st.write(
        f"This permanently deletes all {n_baskets:,} baskets, members and items. "
        "Reports already written to `output/` are not touched."
    )
    with st.container(horizontal=True):
        if st.button(
            "Yes, delete everything", type="primary", icon=":material/delete_forever:"
        ):
            services.baskets.clear_all()
            st.rerun()
        if st.button("Cancel"):
            st.rerun()


if n_baskets:
    st.caption(f"The database currently holds {n_baskets:,} baskets.")
    if st.button("Clear database", icon=":material/delete_forever:"):
        confirm_clear()
else:
    st.caption("The database is empty.")

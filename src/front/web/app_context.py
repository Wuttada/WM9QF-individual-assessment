"""Shared plumbing for the Streamlit pages: the wired services and a few display helpers.

All business logic lives in the core layers; the pages only call it and show results.
"""

from collections.abc import Iterable
from pathlib import Path

import pandas as pd
import streamlit as st

from application.bootstrap import Services, build_services
from domain.analytics.analytics import BasketAnalytics
from domain.analytics.algorithms import AlgorithmService
from domain.models import Basket
from infrastructure.config.settings import Settings

ROOT = Path(__file__).resolve().parents[3]
SAMPLE_CSV = ROOT / "data" / "Supermarket_dataset_PAI.csv"


@st.cache_resource
def get_services() -> Services:
    """One set of services (and one SQLite connection) shared by every session and rerun."""
    return build_services(
        Settings(
            csv_path=SAMPLE_CSV,
            db_path=ROOT / "data" / "basket.db",
            output_dir=ROOT / "output",
            log_path=ROOT / "logs" / "activity.log",
        )
    )


def require_data() -> Services:
    """Services, but stop the page with a hint if nothing has been loaded yet."""
    services = get_services()
    if (
        not isinstance(services.analytics, BasketAnalytics)
        or not hasattr(services.analytics, "basket_lift_graph_networks")
        or not isinstance(services.algorithms, AlgorithmService)
        or not hasattr(services.algorithms, "basket_lift_graph_networks")
    ):
        get_services.clear()
        services = get_services()
    if not services.analytics.overview()["baskets"]:
        st.info(
            "The database is empty. Open **Upload data** and load a CSV file first.",
            icon=":material/upload:",
        )
        st.stop()
    return services


def baskets_to_frame(baskets: Iterable[Basket]) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "basket_id": b.basket_id,
                "member": b.member_number,
                "date": b.purchase_date,
                "units": b.total_units,
                "items": ", ".join(
                    f"{n} x{q}" if q > 1 else n for n, q in sorted(b.items.items())
                ),
            }
            for b in baskets
        ],
        columns=["basket_id", "member", "date", "units", "items"],
    )


def basket_items_frame(basket: Basket | None = None) -> pd.DataFrame:
    """Editable item/quantity table for st.data_editor (empty when creating a basket)."""
    items = basket.items.items() if basket else []
    return pd.DataFrame(list(items), columns=["item", "quantity"]).astype(
        {"quantity": "int64"}
    )


def items_from_editor(edited: pd.DataFrame) -> dict[str, int]:
    """Rows of the item editor -> {item: quantity}, ignoring blank rows."""
    items: dict[str, int] = {}
    for name, qty in zip(edited["item"], edited["quantity"]):
        if pd.isna(name) or not str(name).strip():
            continue
        items[str(name)] = items.get(str(name), 0) + (1 if pd.isna(qty) else int(qty))
    return items


ITEM_EDITOR_CONFIG = {
    "item": st.column_config.TextColumn("Item", required=True),
    "quantity": st.column_config.NumberColumn(
        "Quantity", min_value=1, step=1, default=1, required=True
    ),
}

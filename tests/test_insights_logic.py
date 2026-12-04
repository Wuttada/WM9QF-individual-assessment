import pandas as pd

from front.web.insights_helpers import (
    data_version_from_overview,
    item_pairs_table,
    lift_graph_figure_or_none,
    selected_items_key,
)


def test_data_version_from_overview_normalises_types():
    version = data_version_from_overview(
        {
            "baskets": 3.0,
            "total_records": 12,
            "last_date": pd.Timestamp("2015-03-01"),
        }
    )
    assert version == (3, 12, "2015-03-01 00:00:00")


def test_selected_items_key_is_stable_and_sorted():
    assert selected_items_key(["yogurt", "milk", "milk"]) == (
        "milk",
        "milk",
        "yogurt",
    )


def test_item_pairs_table_returns_expected_columns_for_empty_rules():
    pairs = item_pairs_table(pd.DataFrame())
    assert pairs.empty
    assert pairs.columns.tolist() == [
        "item_a",
        "item_b",
        "support",
        "confidence",
        "lift",
    ]


def test_item_pairs_table_builds_ranked_pairs():
    rules = pd.DataFrame(
        [
            {
                "antecedent": ("bread",),
                "consequent": ("milk",),
                "support": 0.2,
                "confidence": 0.5,
                "lift": 1.2,
            },
            {
                "antecedent": ("milk",),
                "consequent": ("bread",),
                "support": 0.2,
                "confidence": 0.4,
                "lift": 1.1,
            },
        ]
    )
    pairs = item_pairs_table(rules)
    assert pairs.to_dict("records") == [
        {
            "item_a": "bread",
            "item_b": "milk",
            "support": 0.2,
            "confidence": 0.5,
            "lift": 1.2,
        }
    ]


def test_lift_graph_figure_or_none_for_empty_rules():
    assert lift_graph_figure_or_none(pd.DataFrame()) is None


def test_lift_graph_figure_or_none_returns_figure_for_single_item_rules():
    rules = pd.DataFrame(
        [
            {
                "antecedent": ("bread",),
                "consequent": ("milk",),
                "support": 0.2,
                "antecedent_support": 0.4,
                "consequent_support": 0.5,
                "confidence": 0.5,
                "lift": 1.2,
            }
        ]
    )
    figure = lift_graph_figure_or_none(rules)
    assert figure is not None
    assert len(figure.data) >= 1

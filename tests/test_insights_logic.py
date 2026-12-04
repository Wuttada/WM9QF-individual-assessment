import pandas as pd

from front.web.insights_helpers import (
    data_version_from_overview,
    item_pair_kpis,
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


def test_data_version_from_overview_preserves_none_last_date():
    version = data_version_from_overview(
        {
            "baskets": 3,
            "total_records": 12,
            "last_date": None,
        }
    )
    assert version == (3, 12, None)


def test_selected_items_key_is_unique_stable_and_sorted():
    assert selected_items_key(["yogurt", "milk", "milk"]) == ("milk", "yogurt")


def test_selected_items_key_is_order_independent():
    assert selected_items_key(["eggs", "bread", "milk"]) == selected_items_key(
        ["milk", "eggs", "bread"]
    )


def test_selected_items_key_returns_empty_tuple_for_empty_selection():
    assert selected_items_key([]) == ()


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


def test_item_pair_kpis_for_empty_rules():
    assert item_pair_kpis(pd.DataFrame()) == (0, 0, None)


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


def test_item_pair_kpis_for_single_item_pairs():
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
                "antecedent": ("apples",),
                "consequent": ("milk",),
                "support": 0.1,
                "confidence": 0.3,
                "lift": 1.4,
            },
        ]
    )
    assert item_pair_kpis(rules) == (2, 3, 1.4)


def test_item_pair_kpis_count_unique_pairs_only_with_bidirectional_rules():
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
                "lift": 1.2,
            },
        ]
    )
    assert item_pair_kpis(rules) == (1, 2, 1.2)


def test_item_pairs_table_applies_limit_after_lift_sorting():
    rules = pd.DataFrame(
        [
            {
                "antecedent": ("apples",),
                "consequent": ("bananas",),
                "support": 0.3,
                "confidence": 0.6,
                "lift": 1.1,
            },
            {
                "antecedent": ("bread",),
                "consequent": ("milk",),
                "support": 0.2,
                "confidence": 0.5,
                "lift": 1.4,
            },
        ]
    )
    pairs = item_pairs_table(rules, limit=1)
    assert pairs.to_dict("records") == [
        {
            "item_a": "bread",
            "item_b": "milk",
            "support": 0.2,
            "confidence": 0.5,
            "lift": 1.4,
        }
    ]


def test_item_pairs_table_with_zero_limit_returns_empty_with_columns():
    rules = pd.DataFrame(
        [
            {
                "antecedent": ("bread",),
                "consequent": ("milk",),
                "support": 0.2,
                "confidence": 0.5,
                "lift": 1.2,
            }
        ]
    )
    pairs = item_pairs_table(rules, limit=0)
    assert pairs.empty
    assert pairs.columns.tolist() == [
        "item_a",
        "item_b",
        "support",
        "confidence",
        "lift",
    ]


def test_item_pairs_table_filters_out_multi_item_rules():
    rules = pd.DataFrame(
        [
            {
                "antecedent": ("bread", "milk"),
                "consequent": ("eggs",),
                "support": 0.08,
                "confidence": 0.4,
                "lift": 1.3,
            },
            {
                "antecedent": ("bread",),
                "consequent": ("milk",),
                "support": 0.2,
                "confidence": 0.5,
                "lift": 1.2,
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


def test_item_pair_kpis_ignore_multi_item_rules():
    rules = pd.DataFrame(
        [
            {
                "antecedent": ("bread", "milk"),
                "consequent": ("eggs",),
                "support": 0.08,
                "confidence": 0.4,
                "lift": 1.3,
            }
        ]
    )
    assert item_pair_kpis(rules) == (0, 0, None)


def test_item_pairs_table_returns_empty_when_only_multi_item_rules():
    rules = pd.DataFrame(
        [
            {
                "antecedent": ("bread", "milk"),
                "consequent": ("eggs",),
                "support": 0.08,
                "confidence": 0.4,
                "lift": 1.3,
            }
        ]
    )
    pairs = item_pairs_table(rules)
    assert pairs.empty
    assert pairs.columns.tolist() == [
        "item_a",
        "item_b",
        "support",
        "confidence",
        "lift",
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


def test_lift_graph_figure_or_none_for_rules_filtered_out_of_graph():
    rules = pd.DataFrame(
        [
            {
                "antecedent": ("bread", "milk"),
                "consequent": ("eggs",),
                "support": 0.2,
                "antecedent_support": 0.3,
                "consequent_support": 0.5,
                "confidence": 0.5,
                "lift": 1.2,
            }
        ]
    )
    assert lift_graph_figure_or_none(rules) is None


def test_lift_graph_figure_or_none_for_lift_below_threshold():
    rules = pd.DataFrame(
        [
            {
                "antecedent": ("bread",),
                "consequent": ("milk",),
                "support": 0.2,
                "antecedent_support": 0.4,
                "consequent_support": 0.5,
                "confidence": 0.5,
                "lift": 0.95,
            }
        ]
    )
    assert lift_graph_figure_or_none(rules) is None


def test_lift_graph_figure_or_none_for_lift_at_threshold():
    rules = pd.DataFrame(
        [
            {
                "antecedent": ("bread",),
                "consequent": ("milk",),
                "support": 0.2,
                "antecedent_support": 0.4,
                "consequent_support": 0.5,
                "confidence": 0.5,
                "lift": 1.0,
            }
        ]
    )
    figure = lift_graph_figure_or_none(rules)
    assert figure is not None
    assert len(figure.data) >= 1

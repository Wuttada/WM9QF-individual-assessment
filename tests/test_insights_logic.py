import pandas as pd

from front.web.insights_helpers import (
    co_purchase_state_message,
    data_version_from_overview,
    item_pair_kpis,
    item_pairs_table,
    lift_strength_label,
    lift_graph_figure_or_none,
    network_state_message,
    pair_rules_state_message,
    recommendation_state_message,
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


def test_lift_strength_label_for_none():
    assert lift_strength_label(None) == "No qualifying pair rules yet."


def test_lift_strength_label_boundaries():
    assert lift_strength_label(0.9) == "Below 1.0: items co-occur less than chance."
    assert lift_strength_label(1.0) == "1.0-1.2: weak positive association."
    assert lift_strength_label(1.2) == "1.2-1.8: moderate positive association."
    assert lift_strength_label(1.8) == "1.8+: strong positive association."


def test_recommendation_state_message_no_items():
    assert recommendation_state_message([], []) == "No items available yet."


def test_recommendation_state_message_no_selection():
    assert (
        recommendation_state_message(["milk"], [])
        == "Pick basket items to see recommendations."
    )


def test_recommendation_state_message_with_selection():
    assert recommendation_state_message(["milk"], ["milk"]) is None


def test_co_purchase_state_message_no_items():
    assert co_purchase_state_message([], None) == "No items available yet."


def test_co_purchase_state_message_no_item_selected():
    assert (
        co_purchase_state_message(["milk"], None)
        == "Choose an item to see co-purchase counts."
    )


def test_co_purchase_state_message_with_selected_item():
    assert co_purchase_state_message(["milk"], "milk") is None


def test_pair_rules_state_message_when_rules_empty():
    message = pair_rules_state_message(pd.DataFrame(), pd.DataFrame())
    assert (
        message
        == "No association rules found at this support threshold. Try a lower minimum support."
    )


def test_pair_rules_state_message_when_only_multi_item_rules_remain():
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
    message = pair_rules_state_message(rules, pairs)
    assert (
        message
        == "No single-item pairs available at this threshold. Try a lower minimum support."
    )


def test_pair_rules_state_message_when_pairs_exist():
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
    pairs = item_pairs_table(rules)
    assert pair_rules_state_message(rules, pairs) is None


def test_network_state_message_when_rules_empty():
    message = network_state_message(pd.DataFrame(), None)
    assert (
        message
        == "No association rules found at this support threshold. Try a lower minimum support."
    )


def test_network_state_message_when_graph_missing_but_rules_exist():
    rules = pd.DataFrame(
        [
            {
                "antecedent": ("bread",),
                "consequent": ("milk",),
                "support": 0.2,
                "confidence": 0.5,
                "lift": 0.95,
            }
        ]
    )
    message = network_state_message(rules, None)
    assert (
        message
        == "No network to draw from the current rules. Try a lower minimum support."
    )


def test_network_state_message_when_graph_exists():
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
    graph = lift_graph_figure_or_none(
        pd.DataFrame(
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
    )
    assert network_state_message(rules, graph) is None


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


def test_item_pairs_table_with_negative_limit_returns_empty_with_columns():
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
    pairs = item_pairs_table(rules, limit=-1)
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

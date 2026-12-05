from collections import Counter
from datetime import date

import pandas as pd
import pytest

from domain.analytics.algorithms import AlgorithmService, InvertedIndex, top_k
from domain.analytics.lift import lift_analysis
from domain.models import BASKET


def test_inverted_index(repo):
    index = InvertedIndex(repo.to_frame())
    assert index.count(["milk", "bread"]) == 1
    assert index.count(["milk"]) == 2
    assert index.count(["unknown"]) == 0
    assert index.co_occurring("milk") == [("bread", 1)]


def test_top_k_is_deterministic():
    assert top_k(Counter({"b": 2, "a": 2, "c": 1}), 2) == [("a", 2), ("b", 2)]


def test_recommend_uses_rules():
    rows = [
        (f"{index}_20150101", index, "2015-01-01", item, 1)
        for index in range(1, 7)
        for item in (["a", "b"] if index <= 4 else ["a"] if index == 5 else ["c"])
    ]
    frame = pd.DataFrame(
        rows, columns=[BASKET, "Member_number", "Date", "itemDescription", "quantity"]
    )

    class Reader:
        def to_frame(self):
            return frame

    recommendations = AlgorithmService(Reader(), min_support=0.1).recommend(["a"])
    assert recommendations.item.tolist() == ["b"]


def test_lift_analysis_matches_known_values():
    frame = pd.DataFrame(
        [
            ("b1", "a"),
            ("b1", "b"),
            ("b2", "a"),
            ("b2", "b"),
            ("b3", "a"),
            ("b4", "b"),
            ("b5", "c"),
        ],
        columns=[BASKET, "itemDescription"],
    )

    rules = lift_analysis(frame, min_support=0.1, max_len=2, basket_cols=(BASKET,))
    ab = rules[(rules.antecedent == ("a",)) & (rules.consequent == ("b",))].iloc[0]

    assert ab.support == 2 / 5
    assert ab.antecedent_support == 3 / 5
    assert ab.consequent_support == 3 / 5
    assert ab.confidence == pytest.approx(2 / 3)
    assert ab.lift == pytest.approx((2 / 5) / ((3 / 5) * (3 / 5)))


def test_bought_together_respects_start_end_filters():
    frame = pd.DataFrame(
        [
            ("b1", 1, pd.Timestamp("2015-01-01"), "milk", 1),
            ("b1", 1, pd.Timestamp("2015-01-01"), "bread", 1),
            ("b2", 2, pd.Timestamp("2015-02-01"), "milk", 1),
            ("b2", 2, pd.Timestamp("2015-02-01"), "butter", 1),
        ],
        columns=[BASKET, "Member_number", "Date", "itemDescription", "quantity"],
    )

    class Reader:
        def to_frame(self):
            return frame

    service = AlgorithmService(Reader())

    assert service.bought_together("milk", k=2) == [("bread", 1), ("butter", 1)]
    assert service.bought_together("milk", start="2015-01-01", end="2015-01-31") == [
        ("bread", 1)
    ]
    assert service.bought_together(
        "milk", start=date(2015, 2, 1), end=date(2015, 2, 1)
    ) == [("butter", 1)]

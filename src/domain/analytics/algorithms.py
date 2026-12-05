"""AlgorithmService: data structures and algorithms behind the "AI-ready" features.

* InvertedIndex      item -> set of basket ids. Counting how many baskets hold a
                     set of items is a set intersection, starting from the rarest
                     item, instead of a scan over every basket.
* heapq.nlargest     top-k in O(n log k) rather than sorting everything.
* Association rules  support / confidence / lift, reusing basket.lift
                     (implemented with mlxtend's Apriori + association_rules).
* Recommender        ranks items to suggest for a partial basket using those rules.
"""

import heapq
from collections import Counter, defaultdict
from collections.abc import Iterable
from datetime import date

import pandas as pd

from domain.analytics.lift import build_graph, lift_analysis, plot_graph_interactive
from domain.interfaces import BasketReader
from domain.models import BASKET, DATE, ITEM, normalise_item_name


class InvertedIndex:
    """
    Count number of baskets containing items, and co-occurrences.
    """

    def __init__(self, frame: pd.DataFrame) -> None:
        self._baskets_of: dict[str, set[str]] = defaultdict(set)
        self._items_of: dict[str, set[str]] = defaultdict(set)
        for basket, item in zip(frame[BASKET], frame[ITEM]):
            self._baskets_of[item].add(basket)
            self._items_of[basket].add(item)

    def count(self, items: Iterable[str]) -> int:
        """
        Number of baskets containing all of `items`.
        """
        sets = sorted((self._baskets_of.get(i, set()) for i in items), key=len)
        if not sets:
            return 0
        return len(set.intersection(*sets))

    def co_occurring(self, item: str, k: int = 10) -> list[tuple[str, int]]:
        """
        The k items most often in the same basket as `item`, with the basket count.
        """
        counts: Counter[str] = Counter()
        for basket in self._baskets_of.get(item, ()):
            counts.update(self._items_of[basket] - {item})
        return top_k(counts, k)


def top_k(counts: Counter, k: int) -> list[tuple[str, int]]:
    """
    Extract top k items by count using heapq for efficiency.
    Return a list with the n smallest elements from the dataset defined by iterable.
    """
    # Ties broken alphabetically so results are deterministic
    return heapq.nsmallest(k, counts.items(), key=lambda kv: (-kv[1], kv[0]))


class AlgorithmService:
    """
    Service for analytics algorithms.
    Contains lift analysis and recommendations based on baskets co-occurrences.
    """

    def __init__(self, reader: BasketReader, min_support: float = 0.001) -> None:
        self._reader = reader
        self._min_support = min_support

    def _reader_to_frame(
        self, start: date | str | None = None, end: date | str | None = None
    ) -> pd.DataFrame:
        frame = self._reader.to_frame()
        if not isinstance(frame, pd.DataFrame):
            raise TypeError(
                f"BasketReader.to_frame() must return a pandas DataFrame, got {type(frame)!r}"
            )
        if frame.empty:
            return pd.DataFrame(columns=[BASKET, ITEM])
        if start is not None:
            frame = frame[frame[DATE] >= pd.to_datetime(start)]
        if end is not None:
            frame = frame[frame[DATE] <= pd.to_datetime(end)]
        return frame

    def association_rules(
        self,
        max_len: int = 3,
        min_support: float | None = None,
        start: date | str | None = None,
        end: date | str | None = None,
    ) -> pd.DataFrame:
        frame = self._reader_to_frame(start=start, end=end)
        return lift_analysis(
            frame,
            min_support=min_support or self._min_support,
            max_len=max_len,
            basket_cols=(BASKET,),
            item_col=ITEM,
        )

    def basket_lift_graph_networks(
        self,
        min_support: float,
        start: date | str | None = None,
        end: date | str | None = None,
    ):
        """Lift graph of baskets."""
        rules = self.association_rules(min_support=min_support, start=start, end=end)
        graph = build_graph(rules)
        return plot_graph_interactive(graph)

    def bought_together(
        self,
        item: str,
        k: int = 10,
        start: date | str | None = None,
        end: date | str | None = None,
    ) -> list[tuple[str, int]]:
        return InvertedIndex(self._reader_to_frame(start=start, end=end)).co_occurring(
            normalise_item_name(item), k
        )

    def recommend(
        self,
        basket_items: Iterable[str],
        k: int = 5,
        start: date | str | None = None,
        end: date | str | None = None,
    ) -> pd.DataFrame:
        """Items to suggest for a partial basket, best (highest lift, then confidence) first."""
        have = {normalise_item_name(i) for i in basket_items}
        rules = self.association_rules(max_len=2, start=start, end=end)
        if rules.empty:
            return pd.DataFrame(columns=["item", "because", "confidence", "lift"])
        rules = rules[
            rules.antecedent.map(lambda a: a[0] in have)
            & ~rules.consequent.map(lambda c: c[0] in have)
        ]
        best = (
            rules.assign(item=rules.consequent.str[0], because=rules.antecedent.str[0])
            .sort_values(["lift", "confidence"], ascending=False)
            .drop_duplicates("item")
            .head(k)
        )
        return best[["item", "because", "confidence", "lift"]].reset_index(drop=True)

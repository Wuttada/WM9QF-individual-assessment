"""VisualisationService: draws charts from DataFrames and saves them as PNG.

Uses matplotlib's Figure directly (no pyplot) so it works headless and keeps no global state.
"""

from pathlib import Path

import pandas as pd
from matplotlib.figure import Figure

_COLOUR = "#4c78a8"


class VisualisationService:
    def __init__(self, output_dir: Path) -> None:
        self._dir = Path(output_dir)

    def top_items(self, top: pd.DataFrame) -> Path:
        fig, ax = self._figure(8, 5)
        ax.barh(top["item"][::-1], top["units"][::-1], color=_COLOUR)
        ax.set(title="Most purchased items", xlabel="Units sold")
        return self._save(fig, "top_items.png")

    def monthly_trend(self, monthly: pd.DataFrame) -> Path:
        fig, ax = self._figure(10, 4.5)
        ax.plot(monthly["month"], monthly["baskets"], marker="o", color=_COLOUR)
        ax.set(title="Baskets per month", ylabel="Baskets")
        ax.tick_params(axis="x", rotation=60)
        return self._save(fig, "baskets_per_month.png")

    def weekday_pattern(self, weekday: pd.DataFrame) -> Path:
        fig, ax = self._figure(7, 4)
        ax.bar(weekday["weekday"], weekday["baskets"], color=_COLOUR)
        ax.set(title="Baskets by day of week", ylabel="Baskets")
        return self._save(fig, "baskets_per_weekday.png")

    def basket_size(self, sizes: pd.DataFrame) -> Path:
        fig, ax = self._figure(7, 4)
        ax.bar(sizes["n_items"], sizes["baskets"], color=_COLOUR)
        ax.set(
            title="Basket size distribution",
            xlabel="Distinct items in basket",
            ylabel="Baskets",
        )
        return self._save(fig, "basket_size.png")

    def member_activity(self, members: pd.DataFrame) -> Path:
        fig, ax = self._figure(7, 4)
        ax.hist(
            members["baskets"],
            bins=range(1, int(members["baskets"].max()) + 2),
            color=_COLOUR,
            align="left",
        )
        ax.set(title="Shopping trips per member", xlabel="Baskets", ylabel="Members")
        return self._save(fig, "member_activity.png")

    def top_rules(self, rules: pd.DataFrame, n: int = 10) -> Path:
        """Strongest item pairs by lift (each pair once, since lift is symmetric)."""
        pairs = rules[(rules.antecedent < rules.consequent)].head(n)
        labels = [
            f"{a[0]} + {c[0]}" for a, c in zip(pairs.antecedent, pairs.consequent)
        ]
        fig, ax = self._figure(9, 5)
        ax.barh(labels[::-1], pairs["lift"][::-1], color=_COLOUR)
        ax.axvline(1, color="grey", linestyle="--", linewidth=1)
        ax.set(
            title="Items bought together more than chance (lift)",
            xlabel="Lift (1 = independent)",
        )
        return self._save(fig, "top_lift_pairs.png")

    @staticmethod
    def _figure(width: float, height: float):
        fig = Figure(figsize=(width, height), layout="constrained")
        return fig, fig.subplots()

    def _save(self, fig: Figure, name: str) -> Path:
        self._dir.mkdir(parents=True, exist_ok=True)
        path = self._dir / name
        fig.savefig(path, dpi=130)
        return path

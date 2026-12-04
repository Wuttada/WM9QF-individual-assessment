import pandas as pd

from domain.analytics.lift import build_graph, plot_graph_interactive

PAIR_COLUMNS = ["item_a", "item_b", "support", "confidence", "lift"]


def data_version_from_overview(
    overview: dict[str, object],
) -> tuple[int, int, str | None]:
    return (
        int(overview["baskets"]),
        int(overview["total_records"]),
        None if overview["last_date"] is None else str(overview["last_date"]),
    )


def selected_items_key(chosen: list[str]) -> tuple[str, ...]:
    return tuple(sorted(set(chosen)))


def _single_item_pairs(rules: pd.DataFrame) -> pd.DataFrame:
    single = (rules.antecedent.str.len() == 1) & (rules.consequent.str.len() == 1)
    return rules[single & (rules.antecedent < rules.consequent)].sort_values(
        "lift", ascending=False
    )


def item_pairs_table(rules: pd.DataFrame, limit: int = 20) -> pd.DataFrame:
    if rules.empty or limit <= 0:
        return pd.DataFrame(columns=PAIR_COLUMNS)
    pairs = (
        _single_item_pairs(rules)
        .head(limit)
        .assign(
            item_a=lambda d: d.antecedent.str[0],
            item_b=lambda d: d.consequent.str[0],
        )
    )
    return pairs[PAIR_COLUMNS]


def item_pair_kpis(rules: pd.DataFrame) -> tuple[int, int, float | None]:
    if rules.empty:
        return (0, 0, None)

    pairs = _single_item_pairs(rules)
    if pairs.empty:
        return (0, 0, None)

    pair_count = int(len(pairs))
    item_count = len(set(pairs.antecedent.str[0]).union(set(pairs.consequent.str[0])))
    top_lift = float(pairs["lift"].max())
    return (pair_count, item_count, top_lift)


def lift_strength_label(lift: float | None) -> str:
    if lift is None:
        return "No qualifying pair rules yet."
    if lift < 1.0:
        return "Below 1.0: items co-occur less than chance."
    if lift < 1.2:
        return "1.0-1.2: weak positive association."
    if lift < 1.8:
        return "1.2-1.8: moderate positive association."
    return "1.8+: strong positive association."


def recommendation_state_message(items: list[str], chosen: list[str]) -> str | None:
    if not items:
        return "No items available yet."
    if chosen:
        return None
    return "Pick basket items to see recommendations."


def co_purchase_state_message(items: list[str], item: str | None) -> str | None:
    if not items:
        return "No items available yet."
    if item:
        return None
    return "Choose an item to see co-purchase counts."


def pair_rules_state_message(rules: pd.DataFrame, pairs: pd.DataFrame) -> str | None:
    if rules.empty:
        return "No association rules found at this support threshold. Try a lower minimum support."
    if pairs.empty:
        return (
            "No single-item pairs available at this threshold. "
            "Try a lower minimum support."
        )
    return None


def network_state_message(rules: pd.DataFrame, graph) -> str | None:
    if rules.empty:
        return "No association rules found at this support threshold. Try a lower minimum support."
    if graph is None:
        return (
            "No network to draw from the current rules. " "Try a lower minimum support."
        )
    return None


def lift_graph_figure_or_none(rules: pd.DataFrame):
    if rules.empty:
        return None
    graph = build_graph(rules)
    if graph.number_of_nodes() == 0:
        return None
    return plot_graph_interactive(graph)

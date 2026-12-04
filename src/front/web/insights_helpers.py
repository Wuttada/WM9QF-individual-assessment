import pandas as pd

from domain.analytics.lift import build_graph, plot_graph_interactive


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


def item_pairs_table(rules: pd.DataFrame, limit: int = 20) -> pd.DataFrame:
    if rules.empty:
        return pd.DataFrame(
            columns=["item_a", "item_b", "support", "confidence", "lift"]
        )
    single = (rules.antecedent.str.len() == 1) & (rules.consequent.str.len() == 1)
    pairs = (
        rules[single & (rules.antecedent < rules.consequent)]
        .sort_values("lift", ascending=False)
        .head(limit)
        .assign(
            item_a=lambda d: d.antecedent.str[0],
            item_b=lambda d: d.consequent.str[0],
        )
    )
    return pairs[["item_a", "item_b", "support", "confidence", "lift"]]


def item_pair_kpis(rules: pd.DataFrame) -> tuple[int, int, float | None]:
    if rules.empty:
        return (0, 0, None)

    single = (rules.antecedent.str.len() == 1) & (rules.consequent.str.len() == 1)
    pairs = rules[single & (rules.antecedent < rules.consequent)]
    if pairs.empty:
        return (0, 0, None)

    pair_count = int(len(pairs))
    item_count = len(set(pairs.antecedent.str[0]).union(set(pairs.consequent.str[0])))
    top_lift = float(pairs["lift"].max())
    return (pair_count, item_count, top_lift)


def lift_graph_figure_or_none(rules: pd.DataFrame):
    if rules.empty:
        return None
    graph = build_graph(rules)
    if graph.number_of_nodes() == 0:
        return None
    return plot_graph_interactive(graph)

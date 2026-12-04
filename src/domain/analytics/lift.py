"""Lift analysis (single- and multi-item rules) for supermarket transactions.

A transaction (basket) is one member's purchases on one date.
For itemsets A (antecedent) and B (consequent):
    support(X)     = baskets containing X / all baskets
    confidence     = support(A, B) / support(A)
    lift(A -> B)   = support(A, B) / (support(A) * support(B))
Lift > 1: bought together more than chance; = 1: independent; < 1: substitutes.
"""

import matplotlib.pyplot as plt
import networkx as nx
import pandas as pd
import plotly.graph_objects as go
from mlxtend.frequent_patterns import apriori, association_rules
from mlxtend.preprocessing import TransactionEncoder


def load_transactions(path: str) -> pd.DataFrame:
    """Read the supermarket CSV (dates are day-first) and clean item names."""
    df = pd.read_csv(path)
    df["Date"] = pd.to_datetime(df["Date"], dayfirst=True)
    df["itemDescription"] = df["itemDescription"].astype(str).str.strip()
    return df


def lift_analysis(
    df: pd.DataFrame,
    min_support: float = 0.005,
    max_len: int = 3,
    basket_cols: tuple[str, ...] = ("Member_number", "Date"),
    item_col: str = "itemDescription",
) -> pd.DataFrame:
    """Return rules {A, ...} -> {B, ...} with support, confidence and lift.

    `max_len` is the largest total number of items in a rule (antecedent +
    consequent), so 2 gives single-item pairs and 3 adds rules like
    {bread, milk} -> eggs. Rules whose joint support is below `min_support`
    are dropped. Antecedent/consequent are sorted tuples of items.
    Result is sorted by lift, highest first.
    """
    cols = [
        "antecedent",
        "consequent",
        "support",
        "antecedent_support",
        "consequent_support",
        "confidence",
        "lift",
    ]

    baskets = df.groupby(list(basket_cols))[item_col].agg(lambda s: sorted(set(s)))
    if baskets.empty:
        return pd.DataFrame(columns=cols)

    encoder = TransactionEncoder()
    encoded = encoder.fit(baskets.tolist()).transform(baskets.tolist(), sparse=True)
    basket_item = pd.DataFrame.sparse.from_spmatrix(
        encoded,
        index=baskets.index,
        columns=encoder.columns_,
    ).astype(bool)

    frequent = apriori(
        basket_item, min_support=min_support, use_colnames=True, max_len=max_len
    )
    if frequent.empty:
        return pd.DataFrame(columns=cols)

    rules = association_rules(frequent, metric="support", min_threshold=min_support)
    if rules.empty:
        return pd.DataFrame(columns=cols)

    out = rules[
        [
            "antecedents",
            "consequents",
            "support",
            "antecedent support",
            "consequent support",
            "confidence",
            "lift",
        ]
    ].rename(
        columns={
            "antecedent support": "antecedent_support",
            "consequent support": "consequent_support",
        }
    )
    out["antecedent"] = out["antecedents"].map(lambda items: tuple(sorted(items)))
    out["consequent"] = out["consequents"].map(lambda items: tuple(sorted(items)))
    return out[cols].sort_values("lift", ascending=False).reset_index(drop=True)


def build_graph(lift_df: pd.DataFrame, min_lift: float = 1.0) -> nx.Graph:
    """Undirected graph of single-item rules; lift is symmetric so each pair appears once."""
    single = (lift_df.antecedent.str.len() == 1) & (lift_df.consequent.str.len() == 1)
    pairs = lift_df[
        single & (lift_df.lift >= min_lift) & (lift_df.antecedent < lift_df.consequent)
    ]
    g = nx.Graph()
    for r in pairs.itertuples():
        g.add_node(r.antecedent[0], support=r.antecedent_support)
        g.add_node(r.consequent[0], support=r.consequent_support)
        g.add_edge(r.antecedent[0], r.consequent[0], lift=r.lift, support=r.support)
    return g


def plot_graph(g: nx.Graph, path: str | None = None) -> None:
    pos = nx.spring_layout(g, seed=42, weight="lift")  # fixed seed -> reproducible
    sizes = [g.nodes[n]["support"] * 6000 for n in g]
    widths = [max(0.0, (g.edges[e]["lift"] - 0.9) * 8) for e in g.edges]
    fig, ax = plt.subplots(figsize=(12, 9))
    nx.draw_networkx_edges(g, pos, width=widths, alpha=0.5, ax=ax)
    nx.draw_networkx_nodes(g, pos, node_size=sizes, node_color="#4c78a8", ax=ax)
    nx.draw_networkx_labels(g, pos, font_size=8, ax=ax)
    ax.set_title("Item association network (node size = support, edge width = lift)")
    ax.axis("off")
    if path:
        fig.savefig(path, dpi=150, bbox_inches="tight")
    else:
        plt.show()


def plot_graph_interactive(g: nx.Graph, path: str | None = None) -> go.Figure:
    """Plotly version: hover a node to see its partners ranked by lift,
    hover an edge midpoint to see the pair's lift and support. Zoom/pan/drag enabled."""
    pos = nx.spring_layout(g, seed=42, weight="lift")
    fig = go.Figure()

    # One trace per edge so width can scale with lift
    for a, b, d in g.edges(data=True):
        fig.add_trace(
            go.Scatter(
                x=[pos[a][0], pos[b][0]],
                y=[pos[a][1], pos[b][1]],
                mode="lines",
                line={
                    "width": max(0.0, (d["lift"] - 0.9) * 8),
                    "color": "rgba(120,120,120,0.45)",
                },
                hoverinfo="skip",
                showlegend=False,
            )
        )

    # Invisible midpoints give edges a hover tooltip
    mids = [(a, b, d) for a, b, d in g.edges(data=True)]
    fig.add_trace(
        go.Scatter(
            x=[(pos[a][0] + pos[b][0]) / 2 for a, b, _ in mids],
            y=[(pos[a][1] + pos[b][1]) / 2 for a, b, _ in mids],
            mode="markers",
            marker={"size": 8, "opacity": 0},
            showlegend=False,
            hovertext=[
                f"<b>{a} + {b}</b><br>lift {d['lift']:.2f}<br>support {d['support']:.2%}"
                for a, b, d in mids
            ],
            hoverinfo="text",
        )
    )

    def node_text(n: str) -> str:
        nbrs = sorted(g[n].items(), key=lambda kv: -kv[1]["lift"])[:10]
        lines = "<br>".join(f"{m}: lift {d['lift']:.2f}" for m, d in nbrs)
        return f"<b>{n}</b><br>in {g.nodes[n]['support']:.1%} of baskets<br>{g.degree(n)} links<br>{lines}"

    fig.add_trace(
        go.Scatter(
            x=[pos[n][0] for n in g],
            y=[pos[n][1] for n in g],
            mode="markers+text",
            text=list(g),
            textposition="top center",
            textfont_size=9,
            marker={
                "size": [8 + g.nodes[n]["support"] * 250 for n in g],
                "color": "#4c78a8",
                "line": {"width": 1, "color": "white"},
            },
            hovertext=[node_text(n) for n in g],
            hoverinfo="text",
            showlegend=False,
        )
    )

    fig.update_layout(
        title="Item association network (node size = support, edge width = lift)",
        template="plotly_white",
        hovermode="closest",
        height=800,
        xaxis={"visible": False},
        yaxis={"visible": False},
    )
    if path:
        fig.write_html(path)
    return fig

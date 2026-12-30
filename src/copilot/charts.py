"""Picks a chart for a query result and draws it with Plotly.

Fixed rules pick the chart type, not Claude. Every number comes from the query result.

Kurallar:
- One row, numbers only               -> KPI cards (no chart)
- Date + number                       -> line
- Date + category (<=8) + number      -> one line per category
- Unique category + number (<=25)     -> horizontal bar, largest on top
- Anything else                       -> table only
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from decimal import Decimal

from src.copilot.execute import QueryResult

MAX_LINE_SERIES = 8  # more than 8 colors are unreadable
MAX_BAR_ROWS = 25
# Numeric but not a measure: never plotted as a value.
NON_MEASURE_NAMES = {"rank", "row_number", "year", "month_number", "week_number", "quarter"}

# Colorblind-validated categorical palette in fixed order (dataviz reference palette, light mode).
SERIES_COLORS = ("#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647")
TEXT_PRIMARY = "#191919"
TEXT_SECONDARY = "#666666"
GRID_COLOR = "#ececec"


@dataclass(frozen=True)
class ChartSpec:
    kind: str  # kpi | line | multi_line | bar
    x: str | None = None
    y: str | None = None
    color: str | None = None
    values: tuple[str, ...] = ()


def _kind_of(values: list) -> str:
    present = [v for v in values if v is not None]
    if not present:
        return "empty"
    if all(isinstance(v, (dt.date, dt.datetime)) for v in present):
        return "date"
    if all(isinstance(v, (int, float, Decimal)) and not isinstance(v, bool) for v in present):
        return "number"
    if all(isinstance(v, str) for v in present):
        return "text"
    return "other"


def _is_measure(column: str) -> bool:
    name = column.lower()
    return name not in NON_MEASURE_NAMES and not name.endswith("_id") and not name.endswith("_rank")


def column_kinds(result: QueryResult) -> dict[str, str]:
    return {col: _kind_of([row[i] for row in result.rows]) for i, col in enumerate(result.columns)}


def _ranking_measure(result: QueryResult, numbers: list[str]) -> str:
    """The measure the query is sorted by, so the chart shows what the answer ranks.

    Falls back to the first measure when no column follows the row order.
    """
    for column in numbers:
        values = [float(v) for v in _column(result, column) if v is not None]
        if len(values) > 1 and (values == sorted(values, reverse=True) or values == sorted(values)):
            return column
    return numbers[0]


def _headline_measure(numbers: list[str]) -> str:
    """A ratio (rate, pct, share) is the answer; the counts next to it are its inputs."""
    for column in numbers:
        name = column.lower()
        if "rate" in name or name.endswith(("_pct", "_share")):
            return column
    return numbers[0]


def choose_chart(result: QueryResult) -> ChartSpec | None:
    if not result.rows:
        return None
    kinds = column_kinds(result)
    numbers = [c for c, k in kinds.items() if k == "number" and _is_measure(c)]
    dates = [c for c, k in kinds.items() if k == "date"]
    # Readable labels first: product_name beats sku.
    texts = sorted((c for c, k in kinds.items() if k == "text"), key=lambda c: "name" not in c.lower())
    if not numbers:
        return None

    if len(result.rows) == 1 and not dates and len(numbers) <= 4:
        return ChartSpec(kind="kpi", values=tuple(numbers))

    if len(dates) == 1:
        if not texts:
            return ChartSpec(kind="line", x=dates[0], y=_headline_measure(numbers))
        if len(texts) == 1:
            series = {row[result.columns.index(texts[0])] for row in result.rows}
            if len(series) <= MAX_LINE_SERIES:
                return ChartSpec(kind="multi_line", x=dates[0], y=_headline_measure(numbers), color=texts[0])
        return None

    if not dates and texts and len(result.rows) <= MAX_BAR_ROWS:
        labels = [row[result.columns.index(texts[0])] for row in result.rows]
        if len(set(labels)) == len(labels):  # each bar must stand for one thing
            return ChartSpec(kind="bar", x=texts[0], y=_ranking_measure(result, numbers))
    return None


def _to_float(value: object) -> float | None:
    return float(value) if isinstance(value, (int, float, Decimal)) else None


def _column(result: QueryResult, name: str) -> list:
    index = result.columns.index(name)
    return [row[index] for row in result.rows]


def _layout(fig, y_title: str, show_legend: bool = False, height: int = 380):
    fig.update_layout(
        template="plotly_white",
        height=height,
        margin={"l": 8, "r": 8, "t": 24, "b": 8},
        font={"color": TEXT_PRIMARY, "size": 13},
        showlegend=show_legend,
        legend={"orientation": "h", "y": 1.08, "x": 0},
        hoverlabel={"bgcolor": "white"},
        bargap=0.35,
    )
    fig.update_xaxes(title=None, gridcolor=GRID_COLOR, color=TEXT_SECONDARY)
    fig.update_yaxes(title=y_title, gridcolor=GRID_COLOR, color=TEXT_SECONDARY, zeroline=False)
    return fig


def build_figure(result: QueryResult, spec: ChartSpec):
    """Return a Plotly figure. KPI cards have no figure (None)."""
    import plotly.graph_objects as go

    if spec.kind == "kpi":
        return None

    if spec.kind == "line":
        fig = go.Figure(
            go.Scatter(
                x=_column(result, spec.x),
                y=[_to_float(v) for v in _column(result, spec.y)],
                mode="lines+markers",
                line={"color": SERIES_COLORS[0], "width": 2},
                marker={"size": 8},
                name=spec.y,
            )
        )
        fig.update_layout(hovermode="x unified")
        return _layout(fig, spec.y)

    if spec.kind == "multi_line":
        fig = go.Figure()
        xs, ys, groups = _column(result, spec.x), _column(result, spec.y), _column(result, spec.color)
        # Colors are tied to the category (alphabetical), not to its rank.
        for i, group in enumerate(sorted(set(groups))):
            points = sorted((x, y) for x, y, g in zip(xs, ys, groups) if g == group)
            fig.add_trace(
                go.Scatter(
                    x=[p[0] for p in points],
                    y=[_to_float(p[1]) for p in points],
                    mode="lines+markers",
                    line={"color": SERIES_COLORS[i], "width": 2},
                    marker={"size": 8},
                    name=str(group),
                )
            )
        fig.update_layout(hovermode="x unified")
        return _layout(fig, spec.y, show_legend=True)

    if spec.kind == "bar":
        pairs = sorted(
            zip(_column(result, spec.x), _column(result, spec.y)),
            key=lambda p: _to_float(p[1]) or 0,
        )
        fig = go.Figure(
            go.Bar(
                x=[_to_float(p[1]) for p in pairs],
                y=[str(p[0]) for p in pairs],
                orientation="h",
                marker={"color": SERIES_COLORS[0], "line": {"color": "white", "width": 2}},
                hovertemplate="%{y}: %{x:,.2f}<extra></extra>",
            )
        )
        fig = _layout(fig, y_title="", height=max(260, 34 * len(pairs) + 60))
        fig.update_xaxes(title=spec.y)  # values sit on the x axis in a horizontal bar chart
        return fig

    raise ValueError(f"Unknown chart kind: {spec.kind}")

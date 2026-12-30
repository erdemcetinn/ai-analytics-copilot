import datetime as dt
from decimal import Decimal

from src.copilot.charts import SERIES_COLORS, build_figure, choose_chart
from src.copilot.execute import QueryResult


def result(columns, rows):
    return QueryResult(columns=tuple(columns), rows=tuple(tuple(r) for r in rows), truncated=False)


def test_single_row_of_numbers_becomes_kpi_cards():
    spec = choose_chart(result(["units", "return_rate_pct"], [[100, Decimal("10.2")]]))

    assert spec.kind == "kpi"
    assert spec.values == ("units", "return_rate_pct")


def test_date_and_number_becomes_line():
    spec = choose_chart(result(["week_start", "net"], [[dt.date(2026, 1, 5), 1], [dt.date(2026, 1, 12), 2]]))

    assert (spec.kind, spec.x, spec.y) == ("line", "week_start", "net")


def test_date_category_number_becomes_one_line_per_category():
    rows = [[dt.date(2026, 1, 1), "Ninjas", 1], [dt.date(2026, 1, 1), "Sharkie", 2]]

    spec = choose_chart(result(["month", "brand", "net"], rows))

    assert (spec.kind, spec.color) == ("multi_line", "brand")


def test_too_many_series_falls_back_to_table():
    rows = [[dt.date(2026, 1, 1), f"p{i}", i] for i in range(9)]

    assert choose_chart(result(["month", "product", "net"], rows)) is None


def test_category_and_number_becomes_bar():
    spec = choose_chart(result(["product", "net"], [["a", 3], ["b", 5]]))

    assert (spec.kind, spec.x, spec.y) == ("bar", "product", "net")


def test_no_numbers_means_no_chart():
    assert choose_chart(result(["a", "b"], [["x", "y"]])) is None


def test_empty_result_means_no_chart():
    assert choose_chart(result(["a"], [])) is None


def test_bar_is_sorted_so_largest_is_on_top():
    data = result(["product", "net"], [["small", 1], ["big", 9], ["mid", 5]])

    fig = build_figure(data, choose_chart(data))

    assert list(fig.data[0].y) == ["small", "mid", "big"]  # in a horizontal bar Plotly draws the last item on top


def test_series_colors_follow_category_not_rank():
    rows = [[dt.date(2026, 1, 1), "Sharkie", 9], [dt.date(2026, 1, 1), "Ninjas", 1]]
    data = result(["month", "brand", "net"], rows)

    fig = build_figure(data, choose_chart(data))

    colors = {trace.name: trace.line.color for trace in fig.data}
    assert colors == {"Ninjas": SERIES_COLORS[0], "Sharkie": SERIES_COLORS[1]}


def test_month_as_text_with_repeating_labels_is_not_a_bar():
    rows = [["2026-01", "Ninjas", 1], ["2026-01", "Sharkie", 2], ["2026-02", "Ninjas", 3]]

    assert choose_chart(result(["month", "brand", "net"], rows)) is None


def test_rank_and_year_columns_are_not_plotted_as_values():
    rows = [[1, 2026, "Stratus", 9.5], [2, 2026, "DuoZone", 8.1]]

    spec = choose_chart(result(["rank", "year", "product", "net_sales_usd"], rows))

    assert (spec.kind, spec.y) == ("bar", "net_sales_usd")


def test_bar_plots_the_measure_the_result_is_sorted_by():
    rows = [["Stratus", 41000, Decimal("11.6")], ["DuoZone", 57000, Decimal("10.7")], ["Navi", 45000, Decimal("9.9")]]

    spec = choose_chart(result(["product", "units_sold", "net_sales_musd"], rows))

    assert spec.y == "net_sales_musd"


def test_bar_labels_prefer_a_name_column_over_a_code():
    rows = [["NJ-AF-200", "DuoZone Air Fryer", 160861], ["SK-HH-700", "PocketVac Handheld", 131676]]

    spec = choose_chart(result(["sku", "product_name", "units_sold"], rows))

    assert spec.x == "product_name"


def test_line_chart_plots_the_rate_not_its_raw_counts():
    rows = [
        [dt.date(2026, 3, 2), 8000, 880, 0.110],
        [dt.date(2026, 3, 9), 7500, 795, 0.106],
    ]

    spec = choose_chart(result(["week_start", "units_sold", "units_returned", "return_rate"], rows))

    assert spec.kind == "line"
    assert spec.y == "return_rate"

"""UI test: runs the Streamlit app end to end with a fake Claude (free)."""

import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from src.copilot import llm as llm_module
from src.copilot.llm import LLMReply

DB_READY = Path("data/warehouse.duckdb").exists() and Path("data/catalog.json").exists()

MONTHLY_SQL = (
    "SELECT date_trunc('month', f.week_start)::DATE AS month, p.brand, "
    "round(sum(f.net_sales_usd), 2) AS net_sales_usd "
    "FROM marts.fct_product_weekly f JOIN marts.dim_products p ON p.sku = f.sku "
    "WHERE f.week_start >= '2026-01-01' GROUP BY 1, 2 ORDER BY 1, 2"
)


class FakeClaude:
    def __init__(self, *args, **kwargs) -> None:
        pass

    def complete(self, system: str, messages: list[dict]) -> LLMReply:
        if "<response>" in system:  # SQL-writing instructions
            body = json.dumps({"action": "sql", "sql": MONTHLY_SQL, "assumptions": ["sales = net sales"]})
            return LLMReply(text=f"<response>{body}</response>", input_tokens=10, output_tokens=5)
        return LLMReply(text="Sharkie leads every month.", input_tokens=10, output_tokens=5)


@pytest.mark.skipif(not DB_READY, reason="Generate the data and catalog first")
def test_app_answers_and_survives_a_repeated_question(monkeypatch):
    monkeypatch.setattr(llm_module, "BedrockClaude", FakeClaude)
    at = AppTest.from_file(str(Path(__file__).parent.parent / "app.py"), default_timeout=60)
    at.run()

    question = "Monthly net sales by brand in 2026?"
    at.chat_input[0].set_value(question).run()
    at.chat_input[0].set_value(question).run()

    assert not at.exception
    assert not at.error
    assert len(at.get("plotly_chart")) == 2
    assert any("Sharkie leads every month." in m.value for m in at.markdown)

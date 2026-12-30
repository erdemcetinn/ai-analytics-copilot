# AI Analytics Copilot

**Ask your sales data a question in plain English. Get the SQL, a chart and a short answer a manager can act on, in about 15 seconds.**

![Asking for the top 3 best selling products on Amazon US](docs/images/top-products.png)

Most business questions die in a queue: someone has to find the right table, remember how "return rate" is defined, write the SQL and build a chart. This copilot does that loop on its own, and it does it safely:

- **Every number comes from the warehouse.** Claude writes the query. DuckDB computes the result. Claude only explains what came back.
- **Every metric has one definition.** Net sales, gross margin and return rate are defined once in dbt and read from the dbt manifest, so the copilot gives the same number as every other report.
- **Every query is checked before it runs.** Only a single read-only query on approved tables gets through, and it runs on a locked-down connection.
- **Every answer shows its work.** The SQL, the assumptions, the result table, the number of repair attempts and the cost in dollars sit under each answer.

## What it can do

| You ask | The copilot |
|---|---|
| *What was the DuoZone Air Fryer return rate in March 2026?* | 10.2% (3,324 of 32,694 units), with "Non-stick coating peeling" as the top reason |
| *How did monthly net sales change by brand in 2026?* | Draws one line per brand and explains the seasonal peak in November |
| *Compare Ninjas' Black Friday 2026 week with last year.* | About a third more units than 2025, but gross margin fell from 41.5% to 32.7% |
| *What were the top 10 products in Germany in 2026?* | Ranks them by net sales and says so, because "top" was not defined |
| *What is our customer satisfaction score?* | Says the data does not contain that, instead of making something up |
| *Best product?* | Picks a sensible default (net sales) and lists that assumption |

It answers in the language of the question, so a question in Turkish gets an answer in Turkish.

![Monthly net sales by brand as a multi-line chart](docs/images/monthly-by-brand.png)

## The data

A synthetic two-year warehouse (2025 to 2026) for a fictional appliance company with two brands: **Sharkie** (floor care, hair care, air purifiers) and **Ninjas** (kitchen). There are 41 products and 13 sales channels across the US, UK and Germany, with real seasonality, promotions, launches and marketing spend.

Four business stories are hidden in it, and the copilot has to find them from questions alone:

1. **A product defect.** DuoZone Air Fryer returns triple from March 2026, and most of the extra returns say the non-stick coating is peeling.
2. **A stockout.** Stratus Cordless sells out on Amazon US for six weeks in May and June 2026, while other channels keep selling.
3. **A margin trade-off.** Ninjas sells more on Black Friday 2026 than the year before, but deeper discounts eat the margin.
4. **A market launch.** A German direct-to-consumer site opens in March 2026 and ramps up, supported by extra social media spend.

## How it works

```
Question
   |
   v
Context      dbt-generated table cards + real values from the data
   |         (date range, product names, channels, return reasons)
   v
Claude       writes one SQL query, or asks a clarifying question,
   |         or says the data cannot answer it
   v
Validator    parsed with sqlglot: single statement, SELECT only,
   |         approved tables only
   v
Executor     read-only DuckDB, no file or network access, locked settings,
   |         timeout, row cap. On error: back to Claude with the message (max 2 repairs)
   v
Answer       Claude explains the result in 2 to 4 sentences, using only numbers in the result.
             A fixed rule picks the chart: KPI, line, multi-line, bar or table.
```

### Design choices

- **Metrics live in dbt, not in the prompt.** They are defined once in `dbt/models/marts/_marts.yml`. Ratios are always summed first and divided after, never averaged row by row.
- **Claude never sees the raw tables.** It gets short table cards (name, columns, metrics, joins) and writes SQL. It sees at most 200 result rows, only to explain them.
- **Two layers of safety.** The validator rejects anything that is not a single read-only query on approved tables. Even if a query slipped past it, the connection is read-only with external access turned off, so it could not write data or read local files. Both layers are covered by tests, including file-read and multi-statement attacks.
- **It repairs its own mistakes.** If a query fails, the database error goes back to Claude, which fixes the query (up to two times).
- **Charts are chosen by rules, not by the model.** The same kind of result always gets the same kind of chart. Bars use readable product names and follow the measure the answer ranks by. Colors come from a colorblind-validated palette.
- **dbt decides what the copilot may see.** Only models tagged `copilot` go into its catalog.
- **Cost is visible.** Each answer shows its token count and price, and the sidebar keeps a running total. A question costs about $0.03 to $0.07.

## Data model

```
raw  (generator)  ->  staging  (dbt views, cleaned and typed)  ->  marts  (dbt tables)

marts.fct_product_weekly     one row per week x product x channel: sales, cost, margin, returns, stock
marts.dim_products           41 products, 2 brands, 6 categories
marts.dim_channels           13 channels across US, UK and DE (Amazon, Walmart, Currys, MediaMarkt, DTC...)
staging.stg_returns          returns by reason
staging.stg_promotions       promotions and discount levels
staging.stg_marketing_spend  weekly spend by region, brand and media type
```

28 dbt tests check uniqueness, referential integrity and accepted values. They also check that net sales equal gross sales minus discount, and that the mart reconciles to staging with no lost or duplicated rows. Money is stored as DECIMAL, so totals add up to the cent.

## Stack

Python 3.11 · DuckDB · dbt (v2) · Claude on Amazon Bedrock (Anthropic SDK) · sqlglot · Streamlit · Plotly · pytest

## Run it yourself

You need Python 3.11 and an AWS account with access to a Claude model on Amazon Bedrock. The app uses your own AWS credentials. There are no keys in this repo.

```bash
git clone https://github.com/erdemcetinn/ai-analytics-copilot.git
cd ai-analytics-copilot
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 1. Generate the synthetic warehouse (data/warehouse.duckdb)
python -m src.data_gen.generate

# 2. Build the dbt models and run the dbt tests
cd dbt && dbt build && cd ..

# 3. Build the table catalog the copilot reads
python -m src.catalog.build

# 4. Point at your AWS account and a Claude model you have access to
aws configure                       # or any standard AWS credential method
export AWS_REGION=us-east-1
export COPILOT_MODEL_ID=us.anthropic.claude-opus-4-6-v1   # default; change to a model enabled for you

# 5a. Web UI at http://127.0.0.1:8501
streamlit run app.py

# 5b. Or the terminal
python -m src.copilot.ask "Which 5 products had the highest return rate in 2026?"
```

The app listens on 127.0.0.1 only, so nobody else on your network can spend your Bedrock credits.

To browse the models, columns and lineage: `cd dbt && dbt docs generate && dbt docs serve`.

## Tests

```bash
pytest
```

52 tests cover the data generator and its hidden stories, catalog building, the SQL validator, the locked-down executor, the repair loop, the chart rules and an end-to-end UI test. They use a fake LLM, so the suite is free and runs in a few seconds.

## Roadmap

- [x] Synthetic warehouse with hidden business stories
- [x] dbt staging, marts, metric definitions and tests
- [x] Table catalog from the dbt manifest
- [x] Text-to-SQL with validation, safe execution and self-repair
- [x] Streamlit UI with rule-based charts
- [ ] "Why" questions: a tool-using agent that runs several queries to explain a change
- [ ] Evaluation set with known answers and an accuracy score
- [ ] Schema retrieval (RAG), measured against the evaluation set
- [ ] Snowflake version and comparison with Snowflake Cortex Analyst
- [ ] Deployment on AWS Lambda with Terraform

## Note

All companies, brands, products and numbers are fictional and generated by `src/data_gen`.

# AI Analytics Copilot

Ask a business question in plain English and get back the SQL, a chart and a short answer written for a manager. Every number comes from the warehouse, every metric comes from a dbt definition, and every query passes a safety check before it runs.

```
"What was the DuoZone Air Fryer return rate in March 2026, and why?"

  -> 10.2% (3,324 of 32,694 units). "Non-stick coating peeling" drove 57.6% of returns.
```

The data is a synthetic two-year warehouse for a fictional appliance company with two brands, **Sharkie** (floor care, hair care, air purifiers) and **Ninjas** (kitchen). It has realistic seasonality, promotions and product launches, and four hidden business stories that the copilot has to find on its own.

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
   |         catalog tables only
   v
Executor     read-only DuckDB, no file or network access, locked settings,
   |         timeout, row cap.  On error: back to Claude with the message (max 2 repairs)
   v
Answer       Claude explains the result in 2-4 sentences, using only numbers in the result.
             A fixed rule picks the chart (KPI, line, multi-line, bar or table).
```

### Design choices

- **Metrics live in dbt, not in the prompt.** Net sales, gross margin, return rate and stockout weeks are defined once in `dbt/models/marts/_marts.yml`. The copilot reads them from the dbt manifest, so it uses the same formula as every other report. Ratios are always summed first and divided after, never averaged row by row.
- **Claude never sees the raw tables.** It gets short table cards and writes SQL. The database computes every number. Claude only sees the small query result it has to explain.
- **Two layers of safety.** The validator rejects anything that is not a single read-only query on approved tables. The connection is read-only with external access disabled, so a query that slipped past the validator still could not write data or read local files. Both layers are covered by tests.
- **Charts are chosen by rules, not by the model.** Charts use a colorblind-validated palette.
- **Which tables the copilot may use is decided in dbt** with a `copilot` tag.

## Data model

```
raw  (generator)  ->  staging  (dbt views, cleaned and typed)  ->  marts  (dbt tables)

marts.fct_product_weekly   one row per week x product x channel: sales, cost, margin, returns, stock
marts.dim_products         41 products, 2 brands, 6 categories
marts.dim_channels         13 channels across US, UK and DE (Amazon, Walmart, Currys, MediaMarkt, DTC...)
staging.stg_returns        returns by reason
staging.stg_promotions     promotions and discount levels
staging.stg_marketing_spend  weekly spend by region, brand and media type
```

dbt tests check uniqueness, referential integrity, accepted values, that net sales equal gross sales minus discount, and that the mart reconciles to staging with no lost or duplicated rows.

## Stack

Python 3.11, DuckDB, dbt (v2), Claude on Amazon Bedrock (Anthropic SDK), sqlglot, Streamlit, Plotly, pytest.

## Run it yourself

You need Python 3.11 and an AWS account with access to a Claude model on Amazon Bedrock. Your own AWS credentials are used. Nothing in this repo contains keys.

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

A question costs roughly $0.03 to $0.07 with Claude Opus 4.6 and takes about 15 seconds. The UI shows the cost of each answer. The app listens on 127.0.0.1 only.

To browse the models, columns and lineage: `cd dbt && dbt docs generate && dbt docs serve`.

## Tests

```bash
pytest
```

50 tests cover the data generator and its hidden stories, catalog building, the SQL validator (including file-read and multi-statement attacks), the locked-down executor, the repair loop and the chart rules. There is also an end-to-end UI test. All of them use a fake LLM, so the suite is free and runs in a few seconds.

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

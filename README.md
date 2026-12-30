# AI Analytics Copilot

**Ask a company's sales data a question in plain English, and get a trustworthy answer with a chart in about 15 seconds. No SQL, no waiting for an analyst.**

![The app answering "What are the top 3 best selling products in Amazon US?"](docs/images/top-products.png)

## A Monday morning, two ways

Maya runs the kitchen appliances line at a home appliance company. On Monday she hears from customer service that people are complaining about the DuoZone Air Fryer. She needs to know: is this a real problem, how big is it, and what is causing it?

**The usual way.** Maya sends a request to the data team. An analyst finds the right tables, remembers how "return rate" is calculated, writes the SQL, checks it, makes a chart and emails it back. That takes two or three days, if the team isn't busy. Meanwhile the company keeps shipping air fryers.

**With this copilot.** Maya types *"Show the weekly return rate of the DuoZone Air Fryer in 2026."* Fifteen seconds later she sees this:

![The app showing a spike in the DuoZone Air Fryer weekly return rate](docs/images/return-spike.png)

Returns were steady at about 3% a week, then jumped to 11% in March and stayed high until late April. She asks a second question, *"What were the return reasons for the DuoZone Air Fryer in March 2026?"*, and learns that most of the returns say the non-stick coating is peeling. In a couple of minutes she knows the problem is real, when it started and what is causing it, and she can go to the supplier with numbers.

That is the whole idea: **the person with the question gets the answer directly, and the answer is right.**

## What it gives a company

- **Faster decisions.** A question that used to wait days in an analyst's queue is answered in seconds, while it still matters.
- **Analysts do analyst work.** Routine "how much, how many, which one" questions stop landing on the data team, so they can spend their time on harder problems.
- **One version of the truth.** "Return rate" or "gross margin" can be calculated in several ways, which is how two reports end up with two different numbers. Here every metric is defined once, and the copilot has to use that definition. Everyone gets the same number for the same question.
- **Answers you can check.** Every answer comes with the SQL it ran, the assumptions it made (for example "best selling = most units sold") and the result table. Nothing is a black box.
- **Safe by design.** The copilot can only read approved tables. It cannot change or delete anything, and it never makes numbers up: the database calculates them.

## It finds things nobody asked about

Sometimes the most useful answer is to a question you did not know to ask. Here a user only asked how one vacuum sold on Amazon US. The copilot noticed that sales fell to almost zero for six weeks and suggested the product had gone out of stock:

![The app showing Stratus Cordless weekly sales dropping to almost zero on Amazon US](docs/images/stockout.png)

## What happens when you ask a question

1. **The AI writes a query.** Claude, the AI model, gets your question and a short description of the available tables. It writes a SQL query, the language databases understand.
2. **The query is checked.** Before anything runs, the app makes sure the query only *reads* data and only touches approved tables.
3. **The database runs it.** The database does all the math, so the numbers are exact.
4. **The AI explains the result.** Claude reads the small result and writes a short answer in plain English.
5. **The app draws a chart.** It picks the chart type from the shape of the result: a single number, a line over time or a ranked bar chart.

If a query fails, the error goes back to Claude and it fixes the query on its own, up to two times. If the question is unclear, it asks what you mean. If the data can't answer it, it says so instead of guessing.

### Why not just paste the data into a chatbot?

- **The data is too big.** A real sales database has millions of rows. They don't fit in a chat window.
- **AI models are bad at arithmetic over large tables.** Here the database does every calculation.
- **A chatbot doesn't know your definitions.** This copilot reads the company's official metric definitions before it writes a query.

## Example questions

| You ask | The copilot answers |
|---|---|
| *What was the DuoZone Air Fryer return rate in March 2026?* | 10.2% (3,324 of 32,694 units), and the top return reason is "Non-stick coating peeling" |
| *How did monthly net sales change by brand in 2026?* | A line chart per brand, with the November holiday peak explained |
| *Compare Ninjas' Black Friday 2026 week with last year.* | About a third more units sold, but gross margin fell from 41.5% to 32.7% |
| *What were the top 10 products in Germany in 2026?* | A ranked bar chart by net sales |
| *Best product?* | Picks a sensible meaning (highest net sales) and tells you it assumed that |

## The data

The company and its data are **fictional**, so the project can be shared publicly. A Python script generates two years (2025 and 2026) of weekly sales for an imaginary home appliance company with two brands:

- **Sharkie:** vacuum cleaners, hair care, air purifiers
- **Ninjas:** kitchen appliances such as air fryers and blenders

There are 41 products sold through 13 channels (Amazon, Walmart, Currys, MediaMarkt, the company's own website and others) in the US, the UK and Germany. The data has realistic seasons, promotions, product launches, returns, stock levels and marketing spend.

Four business events are hidden in the data, the kind of thing a real company would want to catch early. They test whether the copilot can find them from questions alone:

1. **A product defect.** DuoZone Air Fryer returns triple from March 2026. Most of the extra returns say the coating is peeling.
2. **A stockout.** The Stratus Cordless vacuum sells out on Amazon US for six weeks in May and June 2026.
3. **A margin trade-off.** Ninjas sells more on Black Friday 2026 than the year before, but bigger discounts cut the profit margin.
4. **A market launch.** The company opens its own online store in Germany in March 2026, and sales there ramp up.

## Under the hood

This part is for technical readers.

### Tools

| Tool | What it does here |
|---|---|
| **DuckDB** | A small, fast analytics database that runs inside the app. It plays the role a company data warehouse such as Snowflake would play. |
| **dbt** | Turns the raw generated tables into clean, tested tables and holds the official metric definitions (net sales, gross margin, return rate). |
| **Claude on Amazon Bedrock** | The AI model that writes the SQL and explains results, called through the Anthropic Python SDK. |
| **sqlglot** | Parses each generated query so the app can check it before running it. |
| **Streamlit + Plotly** | The chat web interface and the charts. |
| **pytest** | Automated tests. |

### Flow

```
Question
   |
   v
Context      short descriptions of each table (built from dbt) + real values
   |         from the data, such as product names and the date range
   v
Claude       writes one SQL query, asks a clarifying question,
   |         or says the data cannot answer it
   v
Validator    sqlglot: a single read-only query on approved tables only
   |
   v
Database     read-only DuckDB connection, no file or network access,
   |         time limit, row limit. On error: back to Claude (max 2 repairs)
   v
Answer       Claude explains the result using only its numbers;
             a fixed rule picks the chart
```

### Design choices

- **Metrics are defined in dbt, not in the AI prompt.** They live in `dbt/models/marts/_marts.yml`, and the app reads them from dbt's output. Ratios such as return rate are always "sum, then divide", never an average of row-level percentages.
- **The AI never sees the full data.** It gets table descriptions to write the query, and at most 200 result rows to explain the answer.
- **Two layers of safety.** The validator rejects anything that is not a single read-only query. Even if a bad query got past it, the database connection itself is read-only and cannot read local files or the network. Tests try both kinds of attack.
- **Charts are chosen by rules, not by the AI,** so the same kind of result always gets the same kind of chart. The colors are checked to be readable for colorblind users.
- **dbt decides which tables the AI may use,** through a `copilot` tag on each table.
- **Cost is visible.** Each answer shows its cost, usually $0.03 to $0.07.

### Data layers

```
raw  (generated)  ->  staging  (cleaned, correct types)  ->  marts  (ready for analysis)

marts.fct_product_weekly     one row per week, product and channel: sales, cost, margin, returns, stock
marts.dim_products           the 41 products with brand, category and list price
marts.dim_channels           the 13 sales channels and their regions
staging.stg_returns          returns with the customer's reason
staging.stg_promotions       promotions and discount levels
staging.stg_marketing_spend  weekly marketing spend by region, brand and media type
```

28 dbt tests check the data every time it is rebuilt: no duplicate rows, no broken links between tables, net sales equal gross sales minus discounts, and the final tables add up to the same totals as the source.

## Run it yourself

You need Python 3.11 and an AWS account with access to a Claude model on Amazon Bedrock. The app uses your own AWS credentials. There are no keys in this repo.

```bash
git clone https://github.com/erdemcetinn/ai-analytics-copilot.git
cd ai-analytics-copilot
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 1. Generate the fictional sales data (data/warehouse.duckdb)
python -m src.data_gen.generate

# 2. Build the clean tables and run the data tests
cd dbt && dbt build && cd ..

# 3. Build the table descriptions the AI reads
python -m src.catalog.build

# 4. Point at your AWS account and a Claude model you have access to
aws configure                       # or any standard AWS credential method
export AWS_REGION=us-east-1
export COPILOT_MODEL_ID=us.anthropic.claude-opus-4-6-v1   # default; change to a model enabled for you

# 5a. Open the web app at http://127.0.0.1:8501
streamlit run app.py

# 5b. Or ask from the terminal
python -m src.copilot.ask "Which 5 products had the highest return rate in 2026?"
```

The app only accepts connections from your own computer, so nobody else on your network can use it and spend your AWS credits.

To browse the tables and how they connect: `cd dbt && dbt docs generate && dbt docs serve`.

## Tests

```bash
pytest
```

52 tests cover the data generator and its hidden events, the query checker (including attack attempts), the locked-down database connection, the self-repair loop, the chart rules and the web app. They use a fake AI model, so they are free and run in a few seconds.

## Roadmap

- [x] Fictional sales data with hidden business events
- [x] Clean, tested tables and metric definitions in dbt
- [x] Question to SQL with safety checks and self-repair
- [x] Chat web app with charts
- [ ] "Why" questions: let the AI run several queries in a row to explain a change
- [ ] A test set of questions with known answers, to measure accuracy
- [ ] Smarter table selection for larger databases, measured against that test set
- [ ] A Snowflake version, compared with Snowflake's own Cortex Analyst
- [ ] Deployment on AWS

## Note

All companies, brands, products and numbers are fictional and generated by `src/data_gen`.

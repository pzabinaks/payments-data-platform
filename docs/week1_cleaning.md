## Data quality issues found in the raw export

| # | Issue | Example | Rule |
|---|---|---|---|
| 1 | Column names with spaces / mixed case | `' Customer '`, `Created At` | snake_case, rename to `customer_id` |
| 2 | Status in mixed case | `PAID`, `Paid`, `paid` | lowercase |
| 3 | Trailing spaces in status | `'paid '` | strip |
| 4 | Currency in mixed case | `eur` | uppercase (ISO 4217) |
| 5 | Leading spaces in currency | `' EUR'` | strip |
| 6 | Decimal comma in amounts | `75,50` | convert to `75.50` |
| 7 | Two date formats in one column | `2026-08-01 16:19:49` and `07.09.2026` | parse each format explicitly; the second has no time of day |
| 8 | Missing customer IDs | 482 rows | keep the payment, mark the customer as `UNKNOWN` |
| 9 | Exact duplicate rows | 600 rows | remove, keep the first occurrence |


```bash
# run the cleaning pipeline (expects the raw export in data/raw/payments_raw.csv)
uv run payments-data-platform

# start PostgreSQL and create the tables
cp .env.example .env        # then set your own passwords
   docker compose up -d --wait
   ./scripts/build_warehouse.sh

# fetch ECB rates, then load payments and rates into PostgreSQL
uv run python practice/day03.py
uv run python practice/day04.py

# convert GBP payments to EUR
docker exec -i pg psql -U postgres -d payments < sql/02_gbp_to_eur.sql
```
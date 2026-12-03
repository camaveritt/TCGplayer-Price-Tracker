# TCGplayer Price Tracker

An automated ETL pipeline that fetches live market pricing for a TCGplayer 
seller inventory and delivers a daily flagged price report, with historical 
snapshots stored in PostgreSQL.

## Overview

This project was built to solve a real problem: manually tracking ever-changing
price trends and competitor prices for a TCG card inventory is time-consuming, 
and neglecting it can result in less sales or lost profit. This 
pipeline automates the process entirely — pulling live pricing from the 
JustTCG API, comparing against inventory, and flagging cards that are 
significantly over or under the current market value.

## Features

- Loads active inventory from a TCGplayer seller CSV export
- Fetches live market prices from the JustTCG REST API
- Maps TCGplayer condition strings to JustTCG condition/printing parameters
- Caches card IDs in PostgreSQL to minimize API calls on repeat runs
- Flags each listing as Underpriced, Overpriced, OK, or Unknown (These parameters can be customized in price_check.py)
- Saves daily price snapshots to PostgreSQL for historical trend analysis
- Can be configured to run automatically via Windows Task Scheduler

## Tech Stack

- Python 3.11
- pandas
- psycopg2
- requests
- PostgreSQL

## Project Structure

- `price_check.py`     Main pipeline script
- `price_lookup.py`    JustTCG API integration and condition mapping
- `config.py.example`  Template for API key and database credentials
- `requirements.txt`   Python dependencies


## Setup

1. Clone the repository
2. Install dependencies: `pip install -r requirements.txt`
3. Copy `config.py.example` to `config.py` and fill in your credentials
4. Set up PostgreSQL and run the table creation SQL (see below)
5. Copy `run_price_check.bat.example` to `run_price_check.bat` and update the path to match your project folder location
6. Export your TCGplayer inventory CSV and place it in the project folder. The script looks for the most recent file matching TCGplayer__MyPricing_*.csv in the project folder.
7. Run `python price_check.py`

## Database Setup

Run the following SQL in your PostgreSQL instance to create the required tables:

```sql
CREATE TABLE price_snapshots (
    id                SERIAL PRIMARY KEY,
    snapshot_date     DATE NOT NULL,
    product_line      VARCHAR(50),
    name              VARCHAR(255),
    set_name          VARCHAR(255),
    condition         VARCHAR(100),
    my_price          NUMERIC(10,2),
    low_price         NUMERIC(10,2),
    market_price      NUMERIC(10,2),
    difference        NUMERIC(10,2),
    difference_pct    NUMERIC(8,2),
    flag              VARCHAR(20)
);

CREATE UNIQUE INDEX unique_daily_listing 
ON price_snapshots (snapshot_date, name, set_name, condition);

CREATE TABLE card_ids (
    tcgplayer_id    VARCHAR(20),
    name            VARCHAR(255),
    set_name        VARCHAR(255),
    condition       VARCHAR(100),
    justtcg_card_id VARCHAR(255),
    last_looked_up  DATE,
    PRIMARY KEY (name, set_name, condition)
);
```

## Notes

- Requires a JustTCG API key (free tier available at justtcg.com)
- Free tier is limited to 10 requests per minute — a paid plan is recommended 
  for inventories larger than 10 cards
- TCGplayer does not provide seller inventory API access, so a manual CSV 
  export is required when inventory changes
- Sealed products are excluded from price checking as JustTCG does not 
  provide pricing for sealed items

## License

MIT

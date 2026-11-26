import pandas as pd
import psycopg2
import glob
import os

from datetime import date
from price_lookup import get_prices
from config import DB_PASSWORD

# Find the most recent TCGplayer export in the project folder
csv_files = glob.glob("TCGplayer__MyPricing_*.csv")

if not csv_files:
    raise FileNotFoundError(
        "No TCGplayer export found. Download your pricing CSV from "
        "TCGplayer and place it in the project folder."
    )

latest_csv = max(csv_files, key=os.path.getmtime)
print(f"Loading inventory from: {latest_csv}")

df = pd.read_csv(latest_csv)

# Rename columns
df = df.rename(columns={
    "TCGplayer Id":                  "tcgplayer_id",
    "Product Name":                  "name",
    "Set Name":                      "set_name",
    "Condition":                     "condition",
    "TCG Marketplace Price":         "my_price",
    "TCG Market Price":              "market_price",
    "TCG Low Price With Shipping":   "low_price",
    "Product Line":                  "product_line",
})

# Remove listings with no inventory
df = df[df["Total Quantity"] > 0]

# Remove sealed/unopened products as JustTCG does not track sealed product prices
df = df[df["condition"] != "Unopened"]

# Keep only relevant columns (removing Product Line)
df = df[["tcgplayer_id", "name", "set_name", "condition", "product_line", "my_price", "market_price", "low_price"]]

# Drop rows where my_price is missing
df = df.dropna(subset=["my_price"])

# ── Fetch live prices from JustTCG API ────────────────────────────────────────

print("Fetching live prices from JustTCG...")

inventory_rows = df[["tcgplayer_id", "name", "set_name", "condition", "product_line"]].to_dict(orient="records")
live_prices = get_prices(inventory_rows)

print(f"Got live prices for {len(live_prices)} of {len(df)} listings")
print()

# Apply live price where available, fall back to CSV low_price
def resolve_low_price(row):
    key = (row["name"], row["set_name"], row["condition"])
    if key in live_prices:
        return live_prices[key]
    return None  # no data available

df["low_price"] = df.apply(resolve_low_price, axis=1)

# Calculate difference
df["difference"]     = (df["my_price"] - df["low_price"]).round(2)
df["difference_pct"] = ((df["difference"] / df["low_price"]) * 100).round(1)

# ── Flags ─────────────────────────────────────────────────────────────────────

URGENT_THRESHOLD      = -75    # percent
UNDERPRICED_THRESHOLD = -20    # percent
OVERPRICED_THRESHOLD  =  20    # percent
URGENT_MIN_DOLLARS    = 2.00   # minimum dollar difference to trigger URGENT

def flag(row):
    if pd.isna(row["low_price"]):
        return "Unknown"
    if row["difference_pct"] <= URGENT_THRESHOLD and abs(row["difference"]) >= URGENT_MIN_DOLLARS:
        return "URGENT"
    elif row["difference_pct"] <= UNDERPRICED_THRESHOLD:
        return "Underpriced"
    elif row["difference_pct"] >= OVERPRICED_THRESHOLD:
        return "Overpriced"
    else:
        return "OK"

df["flag"] = df.apply(flag, axis=1)

# ── Summary ───────────────────────────────────────────────────────────────────

print("=" * 60)
print("PRICE CHECK REPORT")
print("=" * 60)
print(f"Total listings:   {len(df)}")
print(f"URGENT:           {len(df[df['flag'] == 'URGENT'])}")
print(f"Underpriced:      {len(df[df['flag'] == 'Underpriced'])}")
print(f"Overpriced:       {len(df[df['flag'] == 'Overpriced'])}")
print(f"OK:               {len(df[df['flag'] == 'OK'])}")
print(f"Unknown:          {len(df[df['flag'] == 'Unknown'])}")
print()

# ── Urgent ────────────────────────────────────────────────────────────────────

urgent = df[df["flag"] == "URGENT"].sort_values("difference")
if len(urgent) > 0:
    print("-" * 60)
    print("URGENT - Likely placeholder prices (fix immediately)")
    print("-" * 60)
    for _, row in urgent.iterrows():
        print(f"  {row['name'][:45]:<45} [{row['condition']}]")
        print(f"  Your price: ${row['my_price']:.2f}  |  Low: ${row['low_price']:.2f}  |  {row['difference_pct']}%")
    print()

# ── Underpriced ───────────────────────────────────────────────────────────────

under = df[df["flag"] == "Underpriced"].sort_values("difference")
if len(under) > 0:
    print("-" * 60)
    print("UNDERPRICED - More than 20% below market")
    print("-" * 60)
    for _, row in under.iterrows():
        print(f"  {row['name'][:45]:<45} [{row['condition']}]")
        print(f"  Your price: ${row['my_price']:.2f}  |  Low: ${row['low_price']:.2f}  |  {row['difference_pct']}%")
    print()

# ── Overpriced ────────────────────────────────────────────────────────────────

over = df[df["flag"] == "Overpriced"].sort_values("difference", ascending=False)
if len(over) > 0:
    print("-" * 60)
    print("OVERPRICED - More than 20% above market")
    print("-" * 60)
    for _, row in over.iterrows():
        print(f"  {row['name'][:45]:<45} [{row['condition']}]")
        print(f"  Your price: ${row['my_price']:.2f}  |  Low: ${row['low_price']:.2f}  |  +{row['difference_pct']}%")
    print()

# ── OK ────────────────────────────────────────────────────────────────────────

ok = df[df["flag"] == "OK"]
if len(ok) > 0:
    print("-" * 60)
    print("OK - Within 20% of market")
    print("-" * 60)
    for _, row in ok.iterrows():
        print(f"  {row['name'][:45]:<45} [{row['condition']}]")
        print(f"  Your price: ${row['my_price']:.2f}  |  Low: ${row['low_price']:.2f}  |  {row['difference_pct']}%")
    print()

# ── Unknown ───────────────────────────────────────────────────────────────────

unknown = df[df["flag"] == "Unknown"]
if len(unknown) > 0:
    print("-" * 60)
    print("UNKNOWN - No recent pricing data available")
    print("-" * 60)
    for _, row in unknown.iterrows():
        print(f"  {row['name'][:45]:<45} [{row['condition']}]")
        print(f"  Your price: ${row['my_price']:.2f}  |  No pricing data found")
    print()

print("=" * 60)
print("Done.")

# ── Save to database ──────────────────────────────────────────────────────────

df = df.where(pd.notnull(df), None)

conn = psycopg2.connect(
    host     = "localhost",
    database = "tcg_price_tracker",
    user     = "postgres",
    password = DB_PASSWORD
)

cursor = conn.cursor()

for _, row in df.iterrows():
    cursor.execute("""
        INSERT INTO price_snapshots (
            snapshot_date, product_line, name, set_name, condition,
            my_price, low_price, market_price, difference, difference_pct, flag
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (snapshot_date, name, set_name, condition) DO UPDATE SET
            my_price       = EXCLUDED.my_price,
            low_price      = EXCLUDED.low_price,
            market_price   = EXCLUDED.market_price,
            difference     = EXCLUDED.difference,
            difference_pct = EXCLUDED.difference_pct,
            flag           = EXCLUDED.flag
    """, (
        date.today(),
        row["product_line"],
        row["name"],
        row["set_name"],
        row["condition"],
        row["my_price"],
        row["low_price"],
        row["market_price"],
        row["difference"],
        row["difference_pct"],
        row["flag"]
    ))

conn.commit()
cursor.close()
conn.close()

print(f"Saved {len(df)} records to database.")
import requests
import psycopg2
import time
from datetime import date
from config import JUSTTCG_API_KEY, DB_PASSWORD

# ── Database connection ───────────────────────────────────────────────────────

def get_db_connection():
    return psycopg2.connect(
        host     = "localhost",
        database = "tcg_price_tracker",
        user     = "postgres",
        password = DB_PASSWORD
    )

# ── Set slug generator ────────────────────────────────────────────────────────

def make_set_slug(set_name, product_line):
    slug = set_name.lower().replace(" ", "-").replace(":", "").replace("'", "").replace(",", "")
    game_suffix = {
        "Magic":               "magic-the-gathering",
        "Pokemon":             "pokemon",
        "YuGiOh":              "yugioh",
        "One Piece Card Game": "one-piece-card-game",
    }
    suffix = game_suffix.get(product_line, product_line.lower())
    return f"{slug}-{suffix}"

# ── Condition/Printing Map ────────────────────────────────────────────────────

CONDITION_MAP = {
    # ── Shared / Generic ──────────────────────────────────────────────────────
    "Near Mint":                                      ("Near Mint",           "Normal"),
    "Lightly Played":                                 ("Lightly Played",      "Normal"),
    "Moderately Played":                              ("Moderately Played",   "Normal"),
    "Heavily Played":                                 ("Heavily Played",      "Normal"),
    "Damaged":                                        ("Damaged",             "Normal"),
    "Unopened":                                       ("Sealed",              "Normal"),

    # ── Magic: The Gathering — Foil ───────────────────────────────────────────
    "Near Mint Foil":                                 ("Near Mint",           "Foil"),
    "Lightly Played Foil":                            ("Lightly Played",      "Foil"),
    "Moderately Played Foil":                         ("Moderately Played",   "Foil"),
    "Heavily Played Foil":                            ("Heavily Played",      "Foil"),
    "Damaged Foil":                                   ("Damaged",             "Foil"),

    # ── Magic: The Gathering — Japanese ──────────────────────────────────────
    "Near Mint - Japanese":                           ("Near Mint",           "Normal - Japanese"),
    "Lightly Played - Japanese":                      ("Lightly Played",      "Normal - Japanese"),
    "Moderately Played - Japanese":                   ("Moderately Played",   "Normal - Japanese"),
    "Heavily Played - Japanese":                      ("Heavily Played",      "Normal - Japanese"),
    "Damaged - Japanese":                             ("Damaged",             "Normal - Japanese"),
    "Near Mint Foil - Japanese":                      ("Near Mint",           "Foil - Japanese"),
    "Lightly Played Foil - Japanese":                 ("Lightly Played",      "Foil - Japanese"),
    "Moderately Played Foil - Japanese":              ("Moderately Played",   "Foil - Japanese"),
    "Heavily Played Foil - Japanese":                 ("Heavily Played",      "Foil - Japanese"),
    "Damaged Foil - Japanese":                        ("Damaged",             "Foil - Japanese"),

    # ── Pokemon ───────────────────────────────────────────────────────────────
    "Near Mint Holofoil":                             ("Near Mint",           "Holofoil"),
    "Lightly Played Holofoil":                        ("Lightly Played",      "Holofoil"),
    "Moderately Played Holofoil":                     ("Moderately Played",   "Holofoil"),
    "Heavily Played Holofoil":                        ("Heavily Played",      "Holofoil"),
    "Damaged Holofoil":                               ("Damaged",             "Holofoil"),
    "Near Mint Reverse Holofoil":                     ("Near Mint",           "Reverse Holofoil"),
    "Lightly Played Reverse Holofoil":                ("Lightly Played",      "Reverse Holofoil"),
    "Moderately Played Reverse Holofoil":             ("Moderately Played",   "Reverse Holofoil"),
    "Heavily Played Reverse Holofoil":                ("Heavily Played",      "Reverse Holofoil"),
    "Damaged Reverse Holofoil":                       ("Damaged",             "Reverse Holofoil"),
    "Near Mint 1st Edition Holofoil":                 ("Near Mint",           "1st Edition Holofoil"),
    "Lightly Played 1st Edition Holofoil":            ("Lightly Played",      "1st Edition Holofoil"),
    "Moderately Played 1st Edition Holofoil":         ("Moderately Played",   "1st Edition Holofoil"),
    "Heavily Played 1st Edition Holofoil":            ("Heavily Played",      "1st Edition Holofoil"),
    "Damaged 1st Edition Holofoil":                   ("Damaged",             "1st Edition Holofoil"),
    "Near Mint Unlimited Holofoil":                   ("Near Mint",           "Unlimited Holofoil"),
    "Lightly Played Unlimited Holofoil":              ("Lightly Played",      "Unlimited Holofoil"),
    "Moderately Played Unlimited Holofoil":           ("Moderately Played",   "Unlimited Holofoil"),
    "Heavily Played Unlimited Holofoil":              ("Heavily Played",      "Unlimited Holofoil"),
    "Damaged Unlimited Holofoil":                     ("Damaged",             "Unlimited Holofoil"),
    "Near Mint 1st Edition":                          ("Near Mint",           "1st Edition"),
    "Lightly Played 1st Edition":                     ("Lightly Played",      "1st Edition"),
    "Moderately Played 1st Edition":                  ("Moderately Played",   "1st Edition"),
    "Heavily Played 1st Edition":                     ("Heavily Played",      "1st Edition"),
    "Damaged 1st Edition":                            ("Damaged",             "1st Edition"),
    "Near Mint Unlimited":                            ("Near Mint",           "Unlimited"),
    "Lightly Played Unlimited":                       ("Lightly Played",      "Unlimited"),
    "Moderately Played Unlimited":                    ("Moderately Played",   "Unlimited"),
    "Heavily Played Unlimited":                       ("Heavily Played",      "Unlimited"),
    "Damaged Unlimited":                              ("Damaged",             "Unlimited"),
    "Near Mint Holofoil Master Ball Pattern":         ("Near Mint",           "Master Ball Pattern"),
    "Lightly Played Holofoil Master Ball Pattern":    ("Lightly Played",      "Master Ball Pattern"),
    "Moderately Played Holofoil Master Ball Pattern": ("Moderately Played",   "Master Ball Pattern"),
    "Heavily Played Holofoil Master Ball Pattern":    ("Heavily Played",      "Master Ball Pattern"),
    "Damaged Holofoil Master Ball Pattern":           ("Damaged",             "Master Ball Pattern"),
    "Near Mint Holofoil Poke Ball Pattern":           ("Near Mint",           "Poke Ball Pattern"),
    "Lightly Played Holofoil Poke Ball Pattern":      ("Lightly Played",      "Poke Ball Pattern"),
    "Moderately Played Holofoil Poke Ball Pattern":   ("Moderately Played",   "Poke Ball Pattern"),
    "Heavily Played Holofoil Poke Ball Pattern":      ("Heavily Played",      "Poke Ball Pattern"),
    "Damaged Holofoil Poke Ball Pattern":             ("Damaged",             "Poke Ball Pattern"),

    # ── Yu-Gi-Oh ──────────────────────────────────────────────────────────────
    "Near Mint Limited Edition":                      ("Near Mint",           "Limited Edition"),
    "Lightly Played Limited Edition":                 ("Lightly Played",      "Limited Edition"),
    "Moderately Played Limited Edition":              ("Moderately Played",   "Limited Edition"),
    "Heavily Played Limited Edition":                 ("Heavily Played",      "Limited Edition"),
    "Damaged Limited Edition":                        ("Damaged",             "Limited Edition"),

    # ── One Piece ─────────────────────────────────────────────────────────────
    "Near Mint Parallel":                             ("Near Mint",           "Parallel"),
    "Lightly Played Parallel":                        ("Lightly Played",      "Parallel"),
    "Moderately Played Parallel":                     ("Moderately Played",   "Parallel"),
    "Heavily Played Parallel":                        ("Heavily Played",      "Parallel"),
    "Damaged Parallel":                               ("Damaged",             "Parallel"),
    "Near Mint Alternate Art":                        ("Near Mint",           "Alternate Art"),
    "Lightly Played Alternate Art":                   ("Lightly Played",      "Alternate Art"),
    "Moderately Played Alternate Art":                ("Moderately Played",   "Alternate Art"),
    "Heavily Played Alternate Art":                   ("Heavily Played",      "Alternate Art"),
    "Damaged Alternate Art":                          ("Damaged",             "Alternate Art"),
}


def get_prices(inventory_rows):
    """
    Takes a list of inventory row dicts and returns a dict of
    (name, set_name, condition) -> live price from JustTCG API.

    Strategy:
    1. Check card_ids table for cached cardId
    2. If not cached, search JustTCG by name + set slug to get cardId
    3. Query JustTCG by cardId + condition + printing to get price
    4. Cache any new cardIds to the database
    """

    conn   = get_db_connection()
    cursor = conn.cursor()
    prices = {}
    new_card_ids = []

    for row in inventory_rows:
        name         = row["name"]
        set_name     = row["set_name"]
        condition    = row["condition"]
        product_line = row["product_line"]
        key          = (name, set_name, condition)

        # ── Step 1: Check cache ───────────────────────────────────────────────
        cursor.execute("""
            SELECT justtcg_card_id FROM card_ids
            WHERE name = %s AND set_name = %s AND condition = %s
        """, (name, set_name, condition))

        cached = cursor.fetchone()

        if cached:
            card_id = cached[0]
        else:
            # ── Step 2: Search by name + set slug ────────────────────────────
            set_slug = make_set_slug(set_name, product_line)

            time.sleep(2)

            r = requests.get(
                "https://api.justtcg.com/v1/cards",
                headers={"x-api-key": JUSTTCG_API_KEY},
                params={"q": name, "set": set_slug}
            )

            data = r.json().get("data", [])
            
            match = next((c for c in data if c["name"].strip().lower() == name.strip().lower()), None)

            if not match:
                print(f"  No JustTCG match: {name} ({set_name})")
                continue

            card_id = match["id"]
            new_card_ids.append((row.get("tcgplayer_id"), name, set_name, condition, card_id))

        # ── Step 3: Query by cardId + condition + printing ────────────────────
        jtcg_condition, jtcg_printing = CONDITION_MAP.get(condition, ("Near Mint", "Normal"))

        if condition not in CONDITION_MAP:
            print(f"  Warning: unmapped condition '{condition}' — defaulting to Near Mint / Normal")

        time.sleep(1)
        
        r2 = requests.get(
            "https://api.justtcg.com/v1/cards",
            headers={"x-api-key": JUSTTCG_API_KEY},
            params={
                "cardId":    card_id,
                "condition": jtcg_condition,
                "printing":  jtcg_printing,
            }
        )

        data2 = r2.json().get("data", [])
        
        for card in data2:
            variants = card.get("variants", [])
            if variants:
                low_price = min(v["price"] for v in variants if v.get("price") is not None)
                prices[key] = low_price

    # ── Step 4: Cache new cardIds ─────────────────────────────────────────────
    for tcgplayer_id, name, set_name, condition, card_id in new_card_ids:
        cursor.execute("""
            INSERT INTO card_ids (tcgplayer_id, name, set_name, condition, justtcg_card_id, last_looked_up)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (name, set_name, condition) DO UPDATE SET
                justtcg_card_id = EXCLUDED.justtcg_card_id,
                last_looked_up  = EXCLUDED.last_looked_up
        """, (tcgplayer_id, name, set_name, condition, card_id, date.today()))

    conn.commit()
    cursor.close()
    conn.close()

    return prices
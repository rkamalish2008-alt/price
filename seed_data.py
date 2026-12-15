"""Database seeder for Price History Tracker.

Populates 3 stores, 18 realistic products across mobiles, laptops, TVs,
groceries, and retail with 96 days of price history (including genuine drops,
fake 'inflate-then-discount' patterns, and slightly misleading offers),
plus a demo user account with sample watchlist and price drop alerts.
"""

import random
from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash
from config import Config
from db import init_db, query_all, query_one, execute_write, execute_many


STORES = [
    ("Amazon", "https://www.amazon.in"),
    ("Flipkart", "https://www.flipkart.com"),
    ("Croma", "https://www.croma.com"),
]

# Pattern types:
#   "genuine"    -> Charged near advertised_orig regularly, then dropped cleanly to near 90d low.
#   "fake_flat"  -> Always hovered near base_price; advertised_orig was never charged.
#   "fake_spike" -> Spiked to advertised_orig for 3-5 days right before sale, then "discounted" back to base_price.
#   "misleading" -> Modest real discount (~8-11%) from typical price, but inflated advertised_orig claims ~35% off.
PRODUCTS = [
    # --- MOBILES ---
    {
        "name": "Samsung Galaxy S24 5G (256GB)",
        "brand": "Samsung",
        "category": "mobiles",
        "description": "6.2-inch Dynamic AMOLED 2X display, Snapdragon flagship processor, 50MP triple camera.",
        "image_url": "/static/images/mobiles.svg",
        "advertised_original_price": 79999,
        "base_price": 74999,
        "sale_price": 58999,
        "pattern": "genuine",
    },
    {
        "name": "OnePlus Nord CE 4 5G (128GB)",
        "brand": "OnePlus",
        "category": "mobiles",
        "description": "6.7-inch 120Hz AMOLED, 100W SUPERVOOC charging, 5500mAh battery.",
        "image_url": "/static/images/mobiles.svg",
        "advertised_original_price": 32999,
        "base_price": 24999,
        "sale_price": 24499,
        "pattern": "fake_spike",
    },
    {
        "name": "Apple iPhone 15 (128GB)",
        "brand": "Apple",
        "category": "mobiles",
        "description": "6.1-inch Super Retina XDR display, A16 Bionic chip, 48MP Main camera with USB-C.",
        "image_url": "/static/images/mobiles.svg",
        "advertised_original_price": 79900,
        "base_price": 71900,
        "sale_price": 64900,
        "pattern": "misleading",
    },
    {
        "name": "Redmi Note 13 Pro 5G (256GB)",
        "brand": "Xiaomi",
        "category": "mobiles",
        "description": "200MP OIS camera, 1.5K CrystalRes AMOLED display, 67W turbo charge.",
        "image_url": "/static/images/mobiles.svg",
        "advertised_original_price": 28999,
        "base_price": 27499,
        "sale_price": 21999,
        "pattern": "genuine",
    },

    # --- LAPTOPS ---
    {
        "name": "Apple MacBook Air M2 (13.6-inch, 16GB/256GB)",
        "brand": "Apple",
        "category": "laptops",
        "description": "M2 chip, Liquid Retina display, fanless aluminum chassis, 18-hour battery life.",
        "image_url": "/static/images/laptops.svg",
        "advertised_original_price": 99900,
        "base_price": 94900,
        "sale_price": 76900,
        "pattern": "genuine",
    },
    {
        "name": "HP Pavilion 15 Ryzen 5 (16GB/512GB SSD)",
        "brand": "HP",
        "category": "laptops",
        "description": "15.6-inch FHD IPS anti-glare laptop with backlit keyboard and fast charge.",
        "image_url": "/static/images/laptops.svg",
        "advertised_original_price": 68990,
        "base_price": 54990,
        "sale_price": 53990,
        "pattern": "fake_flat",
    },
    {
        "name": "Lenovo IdeaPad Slim 3 Intel Core i5 12th Gen",
        "brand": "Lenovo",
        "category": "laptops",
        "description": "Lightweight student laptop with 16GB RAM, 512GB NVMe SSD, and Dolby Audio.",
        "image_url": "/static/images/laptops.svg",
        "advertised_original_price": 64990,
        "base_price": 51990,
        "sale_price": 46990,
        "pattern": "misleading",
    },
    {
        "name": "ASUS Vivobook 16X Creator RTX 3050",
        "brand": "ASUS",
        "category": "laptops",
        "description": "16-inch FHD+ 144Hz display, Intel i5 H-series, NVIDIA RTX 3050 for students & creators.",
        "image_url": "/static/images/laptops.svg",
        "advertised_original_price": 79990,
        "base_price": 74990,
        "sale_price": 58990,
        "pattern": "genuine",
    },

    # --- TVS ---
    {
        "name": "LG 55-inch 4K Ultra HD Smart LED TV (UT80)",
        "brand": "LG",
        "category": "tvs",
        "description": "Alpha 5 AI Processor 4K Gen7, HDR10, webOS 24, Filmmaker Mode.",
        "image_url": "/static/images/tvs.svg",
        "advertised_original_price": 65990,
        "base_price": 59990,
        "sale_price": 44990,
        "pattern": "genuine",
    },
    {
        "name": "Sony Bravia 43-inch 4K Google TV",
        "brand": "Sony",
        "category": "tvs",
        "description": "X1 4K Processor, Live Color, Dolby Audio, Google TV with voice search.",
        "image_url": "/static/images/tvs.svg",
        "advertised_original_price": 59900,
        "base_price": 42900,
        "sale_price": 41900,
        "pattern": "fake_spike",
    },
    {
        "name": "Mi X Series 50-inch 4K Dolby Vision TV",
        "brand": "Xiaomi",
        "category": "tvs",
        "description": "Bezel-less metallic frame, 30W Dolby Audio speakers, PatchWall + Google TV.",
        "image_url": "/static/images/tvs.svg",
        "advertised_original_price": 44999,
        "base_price": 34999,
        "sale_price": 31499,
        "pattern": "misleading",
    },

    # --- GROCERIES ---
    {
        "name": "Fortune Sunlite Refined Sunflower Oil (5L Jar)",
        "brand": "Fortune",
        "category": "groceries",
        "description": "Light, healthy cooking oil fortified with Vitamins A and D, 5-liter family pack.",
        "image_url": "/static/images/groceries.svg",
        "advertised_original_price": 920,
        "base_price": 695,
        "sale_price": 685,
        "pattern": "fake_flat",
    },
    {
        "name": "Tata Sampann Unpolished Toor Dal (2 kg)",
        "brand": "Tata Sampann",
        "category": "groceries",
        "description": "Protein-rich unpolished arhar/toor dal retaining natural taste and nutrition.",
        "image_url": "/static/images/groceries.svg",
        "advertised_original_price": 440,
        "base_price": 410,
        "sale_price": 329,
        "pattern": "genuine",
    },
    {
        "name": "India Gate Basmati Rice Classic (5 kg)",
        "brand": "India Gate",
        "category": "groceries",
        "description": "Aged extra-long grain basmati rice ideal for biryani and daily meals.",
        "image_url": "/static/images/groceries.svg",
        "advertised_original_price": 1150,
        "base_price": 890,
        "sale_price": 825,
        "pattern": "misleading",
    },
    {
        "name": "Happilo Premium California Almonds (1 kg)",
        "brand": "Happilo",
        "category": "groceries",
        "description": "Crunchy, non-pareil raw California almonds packed in resealable freshness pouch.",
        "image_url": "/static/images/groceries.svg",
        "advertised_original_price": 1295,
        "base_price": 849,
        "sale_price": 835,
        "pattern": "fake_spike",
    },

    # --- RETAIL ---
    {
        "name": "Sony WH-1000XM5 Wireless ANC Headphones",
        "brand": "Sony",
        "category": "retail",
        "description": "Industry-leading active noise cancellation, 30-hour battery, multipoint Bluetooth.",
        "image_url": "/static/images/retail.svg",
        "advertised_original_price": 34990,
        "base_price": 31990,
        "sale_price": 23990,
        "pattern": "genuine",
    },
    {
        "name": "Philips Air Fryer HD9252/90 (4.1L Digital)",
        "brand": "Philips",
        "category": "retail",
        "description": "Rapid Air Technology with up to 90% less fat, 7 preset touchscreen cooking modes.",
        "image_url": "/static/images/retail.svg",
        "advertised_original_price": 11995,
        "base_price": 7995,
        "sale_price": 7899,
        "pattern": "fake_flat",
    },
    {
        "name": "American Tourister 32L Laptop Backpack",
        "brand": "American Tourister",
        "category": "retail",
        "description": "Water-resistant college & travel backpack with 3 compartments and padded laptop sleeve.",
        "image_url": "/static/images/retail.svg",
        "advertised_original_price": 2800,
        "base_price": 1799,
        "sale_price": 1599,
        "pattern": "misleading",
    },
]


def _generate_daily_price(day_idx, total_days, prod, rng):
    """Generate a realistic daily market price curve for a product pattern."""
    orig = float(prod["advertised_original_price"])
    base = float(prod["base_price"])
    sale = float(prod["sale_price"])
    pattern = prod["pattern"]
    noise = rng.uniform(-0.015, 0.015)

    if pattern == "genuine":
        # Charged near advertised_orig for ~40 days, then drifted near base, then dropped cleanly
        if day_idx < 35:
            price = orig * (0.97 + rng.uniform(-0.02, 0.02))
        elif day_idx < total_days - 10:
            price = base * (1.0 + noise)
        elif day_idx < total_days - 4:
            # Gradual step-down into the sale
            progress = (day_idx - (total_days - 10)) / 6.0
            price = base - (base - sale) * progress
        else:
            price = sale * (1.0 + rng.uniform(-0.005, 0.01))

    elif pattern == "fake_flat":
        # Never charged orig; stayed flat around base_price the whole time
        if day_idx == total_days - 1:
            price = sale
        else:
            price = base * (1.0 + noise)

    elif pattern == "fake_spike":
        # Stayed at base_price for ~86 days, spiked to orig for 4 days before sale, then "dropped" to sale (~base)
        if total_days - 8 <= day_idx <= total_days - 4:
            price = orig * rng.uniform(0.98, 1.01)
        elif day_idx == total_days - 1:
            price = sale
        else:
            price = base * (1.0 + noise)

    else:  # "misleading"
        # Charged around base_price (well below advertised_orig), occasional brief dips, now modest drop
        if 25 <= day_idx <= 29:
            # Brief past dip lower than current sale (so 90d low is slightly below today's price)
            price = sale * 0.91
        elif day_idx >= total_days - 3:
            price = sale * (1.0 + rng.uniform(-0.005, 0.005))
        else:
            price = base * (1.0 + noise)

    return max(50.0, round(price, 2))


def seed_database(force=False):
    """Initialize tables and populate sample data if empty (or when force=True)."""
    init_db()

    existing_products = query_one("SELECT COUNT(*) AS cnt FROM products")
    if existing_products and existing_products["cnt"] > 0 and not force:
        return False

    if force:
        execute_write("DELETE FROM alerts")
        execute_write("DELETE FROM watchlist")
        execute_write("DELETE FROM price_history")
        execute_write("DELETE FROM products")
        execute_write("DELETE FROM stores")
        execute_write("DELETE FROM users")
        if Config.DB_BACKEND == "sqlite":
            execute_write("DELETE FROM sqlite_sequence")

    # 1. Insert stores
    store_ids = {}
    for name, url in STORES:
        existing = query_one("SELECT id FROM stores WHERE name = ?", (name,))
        if existing:
            store_ids[name] = existing["id"]
        else:
            store_ids[name] = execute_write(
                "INSERT INTO stores (name, website_url) VALUES (?, ?)", (name, url)
            )

    # 2. Insert products and 96 days of price history across all 3 stores
    rng = random.Random(42)
    total_days = 96
    today = datetime.now().replace(hour=10, minute=0, second=0, microsecond=0)
    start_date = today - timedelta(days=total_days - 1)

    history_batch = []
    product_ids = []

    for idx, prod in enumerate(PRODUCTS):
        pid = execute_write(
            """
            INSERT INTO products (name, brand, category, description, image_url, advertised_original_price)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                prod["name"],
                prod["brand"],
                prod["category"],
                prod["description"],
                prod["image_url"],
                prod["advertised_original_price"],
            ),
        )
        product_ids.append(pid)

        # Rotate which store is cheapest so comparison table is varied and realistic
        cheapest_store_idx = idx % len(STORES)

        for day_idx in range(total_days):
            recorded_at = (start_date + timedelta(days=day_idx)).strftime("%Y-%m-%d %H:%M:%S")
            market_low = _generate_daily_price(day_idx, total_days, prod, rng)

            for s_idx, (store_name, _) in enumerate(STORES):
                if s_idx == cheapest_store_idx:
                    store_price = market_low
                elif s_idx == (cheapest_store_idx + 1) % len(STORES):
                    store_price = round(market_low * rng.uniform(1.015, 1.045), 2)
                else:
                    store_price = round(market_low * rng.uniform(1.03, 1.075), 2)

                # Round clean integer INR prices for realistic retail display
                store_price = float(round(store_price))
                history_batch.append((pid, store_ids[store_name], store_price, recorded_at))

    execute_many(
        "INSERT INTO price_history (product_id, store_id, price, recorded_at) VALUES (?, ?, ?, ?)",
        history_batch,
    )

    # 3. Create a demo user account
    demo_user = query_one("SELECT id FROM users WHERE email = ?", ("demo@pricetracker.in",))
    if not demo_user:
        demo_uid = execute_write(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            ("Aarav Sharma", "demo@pricetracker.in", generate_password_hash("Demo@123")),
        )

        # Seed 3 watchlist items for demo user
        if len(product_ids) >= 6:
            sample_watch = [
                (demo_uid, product_ids[0], 68999.0),  # Samsung S24 (dropped!)
                (demo_uid, product_ids[4], 88900.0),  # MacBook Air M2 (dropped!)
                (demo_uid, product_ids[5], 53990.0),  # HP Pavilion (fake flat)
            ]
            for uid, pid, added_p in sample_watch:
                execute_write(
                    "INSERT INTO watchlist (user_id, product_id, added_price) VALUES (?, ?, ?)",
                    (uid, pid, added_p),
                )

            # Seed 2 alerts: one already triggered, one active waiting for a lower price
            now_str = today.strftime("%Y-%m-%d %H:%M:%S")
            execute_write(
                """
                INSERT INTO alerts (user_id, product_id, target_price, is_triggered, is_read, triggered_at)
                VALUES (?, ?, ?, 1, 0, ?)
                """,
                (demo_uid, product_ids[0], 60000.0, now_str),
            )
            execute_write(
                """
                INSERT INTO alerts (user_id, product_id, target_price, is_triggered, is_read)
                VALUES (?, ?, ?, 0, 0)
                """,
                (demo_uid, product_ids[2], 62000.0),
            )

    return True


if __name__ == "__main__":
    seeded = seed_database(force=True)
    products = query_all("SELECT id FROM products")
    rows = query_one("SELECT COUNT(*) AS cnt FROM price_history")
    print(f"Seed complete: {len(products)} products, {rows['cnt']} price_history records.")

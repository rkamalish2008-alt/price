"""
Seeds the database with 3 stores, 18 realistic products across mobiles, laptops,
TVs, groceries, and retail, 100 days of daily price history per store, and a demo user.
"""

import random
from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash

import db

STORES = [
    ("Amazon", "https://www.amazon.in", "#FF9900"),
    ("Flipkart", "https://www.flipkart.com", "#2874F0"),
    ("Croma", "https://www.croma.com", "#00A99D"),
]

# Pattern types:
# - "genuine": regular price ~ adv_mrp for first 75-85 days, genuine drop in last 10-15 days
# - "fake": steady low price for 80+ days, brief pre-sale spike, then "sale" back to usual price against high MRP
# - "misleading": modest real dip (8-12%) vs median, while advertising inflated MRP discount
PRODUCTS = [
    # --- MOBILES ---
    {
        "name": "Apple iPhone 15 (128GB, Black)",
        "slug": "apple-iphone-15-128gb",
        "category": "mobiles",
        "brand": "Apple",
        "image_url": "/static/images/iphone15.svg",
        "description": "6.1-inch Super Retina XDR display, A16 Bionic chip, 48MP main camera, USB-C.",
        "advertised_original_price": 79900,
        "usual_price": 71900,
        "current_price": 57999,
        "pattern": "genuine",
    },
    {
        "name": "Samsung Galaxy S24 5G (256GB)",
        "slug": "samsung-galaxy-s24-5g",
        "category": "mobiles",
        "brand": "Samsung",
        "image_url": "/static/images/galaxys24.svg",
        "description": "6.2-inch Dynamic AMOLED 2X 120Hz display, Galaxy AI features, 50MP triple camera.",
        "advertised_original_price": 84999,
        "usual_price": 66999,
        "current_price": 62999,
        "pattern": "misleading",
    },
    {
        "name": "OnePlus 12R 5G (8GB RAM, 256GB)",
        "slug": "oneplus-12r-5g",
        "category": "mobiles",
        "brand": "OnePlus",
        "image_url": "/static/images/oneplus12r.svg",
        "description": "Snapdragon 8 Gen 2, 5500mAh battery with 100W SUPERVOOC fast charging, 120Hz ProXDR.",
        "advertised_original_price": 45999,
        "usual_price": 37999,
        "current_price": 37499,
        "pattern": "fake",
    },
    {
        "name": "Redmi Note 13 Pro 5G (128GB)",
        "slug": "redmi-note-13-pro-5g",
        "category": "mobiles",
        "brand": "Xiaomi",
        "image_url": "/static/images/redminote13.svg",
        "description": "200MP OIS camera, 1.5K 120Hz AMOLED display, Snapdragon 7s Gen 2 processor.",
        "advertised_original_price": 28999,
        "usual_price": 24999,
        "current_price": 19499,
        "pattern": "genuine",
    },
    # --- LAPTOPS ---
    {
        "name": "Apple MacBook Air M2 (13.6-inch, 8GB/256GB)",
        "slug": "apple-macbook-air-m2",
        "category": "laptops",
        "brand": "Apple",
        "image_url": "/static/images/macbookm2.svg",
        "description": "M2 chip with 8-core CPU, Liquid Retina display, MagSafe 3, up to 18 hours battery.",
        "advertised_original_price": 114900,
        "usual_price": 96900,
        "current_price": 76990,
        "pattern": "genuine",
    },
    {
        "name": "HP Victus Gaming Laptop (Ryzen 5 / RTX 3050)",
        "slug": "hp-victus-gaming-ryzen5",
        "category": "laptops",
        "brand": "HP",
        "image_url": "/static/images/hpvictus.svg",
        "description": "15.6-inch FHD 144Hz IPS display, 16GB DDR4 RAM, 512GB NVMe SSD, NVIDIA RTX 3050.",
        "advertised_original_price": 78999,
        "usual_price": 59990,
        "current_price": 58990,
        "pattern": "fake",
    },
    {
        "name": "Lenovo IdeaPad Slim 5 (Intel Core i5 13th Gen)",
        "slug": "lenovo-ideapad-slim-5",
        "category": "laptops",
        "brand": "Lenovo",
        "image_url": "/static/images/ideapad5.svg",
        "description": "14-inch WUXGA OLED display, 16GB LPDDR5, 512GB SSD, backlit keyboard, metal chassis.",
        "advertised_original_price": 74990,
        "usual_price": 58490,
        "current_price": 53990,
        "pattern": "misleading",
    },
    {
        "name": "ASUS Vivobook 16 (Core i5 / 16GB / 512GB)",
        "slug": "asus-vivobook-16",
        "category": "laptops",
        "brand": "ASUS",
        "image_url": "/static/images/vivobook16.svg",
        "description": "16-inch FHD+ anti-glare display, 180-degree lay-flat hinge, fingerprint sensor.",
        "advertised_original_price": 62990,
        "usual_price": 52990,
        "current_price": 43990,
        "pattern": "genuine",
    },
    # --- TVs ---
    {
        "name": "Sony Bravia 55-inch 4K Ultra HD Google TV",
        "slug": "sony-bravia-55-4k",
        "category": "tvs",
        "brand": "Sony",
        "image_url": "/static/images/sonybravia55.svg",
        "description": "X1 4K Processor, Dolby Audio, Motionflow XR, Apple AirPlay & Google Assistant.",
        "advertised_original_price": 99900,
        "usual_price": 66990,
        "current_price": 52990,
        "pattern": "genuine",
    },
    {
        "name": "Samsung Crystal 4K Vivid 43-inch Smart TV",
        "slug": "samsung-crystal-4k-43",
        "category": "tvs",
        "brand": "Samsung",
        "image_url": "/static/images/samsungtv43.svg",
        "description": "Crystal Processor 4K, PurColor, Q-Symphony sound, Tizen Smart TV platform.",
        "advertised_original_price": 49900,
        "usual_price": 30990,
        "current_price": 30490,
        "pattern": "fake",
    },
    {
        "name": "LG 50-inch 4K UHD Smart LED TV",
        "slug": "lg-50-4k-uhd-tv",
        "category": "tvs",
        "brand": "LG",
        "image_url": "/static/images/lgtv50.svg",
        "description": "Alpha 5 AI Processor 4K Gen6, HDR10 Pro, Filmmaker Mode, webOS 23.",
        "advertised_original_price": 64990,
        "usual_price": 43990,
        "current_price": 39990,
        "pattern": "misleading",
    },
    # --- GROCERIES ---
    {
        "name": "Fortune Sunlite Refined Sunflower Oil (5L Jar)",
        "slug": "fortune-sunflower-oil-5l",
        "category": "groceries",
        "brand": "Fortune",
        "image_url": "/static/images/fortuneoil.svg",
        "description": "Light and healthy refined sunflower cooking oil fortified with Vitamins A and D.",
        "advertised_original_price": 950,
        "usual_price": 675,
        "current_price": 665,
        "pattern": "fake",
    },
    {
        "name": "Daawat Rozana Gold Basmati Rice (5 kg)",
        "slug": "daawat-basmati-rice-5kg",
        "category": "groceries",
        "brand": "Daawat",
        "image_url": "/static/images/daawatrice.svg",
        "description": "Aged medium-grain basmati rice ideal for everyday biryani, pulao, and steamed meals.",
        "advertised_original_price": 625,
        "usual_price": 510,
        "current_price": 415,
        "pattern": "genuine",
    },
    {
        "name": "Tata Tea Gold Leaf Tea (1 kg Pack)",
        "slug": "tata-tea-gold-1kg",
        "category": "groceries",
        "brand": "Tata",
        "image_url": "/static/images/tatatea.svg",
        "description": "Rich Assam CTC tea blended with 15% gently rolled long aroma leaves.",
        "advertised_original_price": 680,
        "usual_price": 530,
        "current_price": 489,
        "pattern": "misleading",
    },
    {
        "name": "Aashirvaad Shudh Chakki Whole Wheat Atta (10 kg)",
        "slug": "aashirvaad-atta-10kg",
        "category": "groceries",
        "brand": "Aashirvaad",
        "image_url": "/static/images/aashirvaad.svg",
        "description": "100% whole wheat flour ground using traditional chakki process for soft rotis.",
        "advertised_original_price": 595,
        "usual_price": 455,
        "current_price": 449,
        "pattern": "fake",
    },
    # --- RETAIL & ACCESSORIES ---
    {
        "name": "Sony WH-1000XM5 Wireless Noise Cancelling Headphones",
        "slug": "sony-wh-1000xm5",
        "category": "retail",
        "brand": "Sony",
        "image_url": "/static/images/sonyxm5.svg",
        "description": "Industry-leading ANC with 8 microphones, 30-hour battery life, multipoint Bluetooth.",
        "advertised_original_price": 34990,
        "usual_price": 29990,
        "current_price": 22990,
        "pattern": "genuine",
    },
    {
        "name": "Philips Essential Air Fryer HD9200 (4.1L)",
        "slug": "philips-air-fryer-hd9200",
        "category": "retail",
        "brand": "Philips",
        "image_url": "/static/images/philipsfryer.svg",
        "description": "Rapid Air technology for crispy frying with up to 90% less fat, 7 presets.",
        "advertised_original_price": 9995,
        "usual_price": 6495,
        "current_price": 6399,
        "pattern": "fake",
    },
    {
        "name": "Nike Revolution 7 Men's Running Shoes",
        "slug": "nike-revolution-7",
        "category": "retail",
        "brand": "Nike",
        "image_url": "/static/images/nikerev7.svg",
        "description": "Soft foam midsole cushioning, breathable mesh upper, durable traction outsole.",
        "advertised_original_price": 4995,
        "usual_price": 3795,
        "current_price": 3395,
        "pattern": "misleading",
    },
]


def _round_price(val: float) -> float:
    """Round prices realistically depending on magnitude."""
    if val >= 10000:
        return float(round(val / 100) * 100 - 1) if round(val) % 10 != 0 else float(round(val))
    if val >= 1000:
        return float(round(val / 10) * 10)
    return float(round(val))


def _generate_history_points(
    rng: random.Random,
    product: dict,
    store_ids: list[int],
    days: int = 100,
) -> list[tuple[int, float, str]]:
    """
    Generate `days` days of realistic price_history tuples: (store_id, price, recorded_at_str).
    Each store tracks the product with small realistic spreads (+0% to +4%).
    """
    # Keep seeded timestamps earlier than current time so live simulations always sort newer
    now = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    adv_mrp = float(product["advertised_original_price"])
    usual = float(product["usual_price"])
    curr = float(product["current_price"])
    pattern = product["pattern"]

    rows: list[tuple[int, float, str]] = []

    # Assign which store has the cheapest price today
    cheapest_idx = rng.randrange(len(store_ids))

    for day_offset in range(days, -1, -1):
        dt = now - timedelta(days=day_offset)
        dt_str = dt.strftime("%Y-%m-%d %H:%M:%S")

        # Determine base daily market price according to pattern
        if pattern == "genuine":
            if day_offset > 35:
                # Charged at or near advertised/high price for ~65 days
                base = adv_mrp * rng.uniform(0.95, 1.0) if day_offset > 65 else usual * rng.uniform(0.98, 1.03)
            elif day_offset > 12:
                # Usual market price with small fluctuations
                base = usual * rng.uniform(0.97, 1.03)
            elif day_offset > 4:
                # Gradual drop into genuine sale
                progress = (12 - day_offset) / 8.0
                base = usual - (usual - curr) * progress
            else:
                # At true historical low right now
                base = curr * rng.uniform(1.0, 1.015)

        elif pattern == "fake":
            if 6 <= day_offset <= 10:
                # Artificial pre-sale price hike ("inflate before discounting")
                base = adv_mrp * rng.uniform(0.94, 0.99)
            elif day_offset <= 5:
                # "Discounted" right back to what it always cost
                base = curr * rng.uniform(0.995, 1.01)
            else:
                # Steady usual price for 85+ days
                base = usual * rng.uniform(0.98, 1.02)

        else:  # "misleading"
            if day_offset > 75:
                base = adv_mrp * rng.uniform(0.90, 0.96)
            elif day_offset > 8:
                base = usual * rng.uniform(0.97, 1.04)
            else:
                base = curr * rng.uniform(0.99, 1.02)

        for idx, store_id in enumerate(store_ids):
            if day_offset == 0:
                # Today's exact snapshot: ensure cheapest store hits `curr`
                if idx == cheapest_idx:
                    store_price = curr
                else:
                    markup = rng.uniform(1.02, 1.08)
                    store_price = _round_price(curr * markup)
            else:
                # Store-specific small variation around daily market base
                store_spread = 1.0 + (idx * 0.015) + rng.uniform(-0.012, 0.018)
                store_price = _round_price(max(10.0, base * store_spread))

            rows.append((store_id, store_price, dt_str))

    return rows


def seed_database(force: bool = False) -> None:
    """Initialize schema and populate sample stores, products, price history, and demo user."""
    db.init_db()

    existing = db.query_one("SELECT COUNT(*) AS cnt FROM products")
    if existing and existing["cnt"] > 0 and not force:
        return

    if force:
        db.execute_write("DELETE FROM alerts")
        db.execute_write("DELETE FROM watchlist")
        db.execute_write("DELETE FROM price_history")
        db.execute_write("DELETE FROM products")
        db.execute_write("DELETE FROM stores")
        db.execute_write("DELETE FROM users")
        if db.config.DB_BACKEND == "sqlite":
            db.execute_write(
                "DELETE FROM sqlite_sequence WHERE name IN ('users','stores','products','price_history','watchlist','alerts')"
            )

    # Insert stores
    store_ids: list[int] = []
    for name, url, color in STORES:
        row = db.query_one("SELECT id FROM stores WHERE name = ?", (name,))
        if row:
            store_ids.append(row["id"])
        else:
            sid = db.execute_write(
                "INSERT INTO stores (name, website_url, badge_color) VALUES (?, ?, ?)",
                (name, url, color),
            )
            store_ids.append(sid)

    rng = random.Random(42)

    # Insert products & 100+ days of history
    all_history_rows: list[tuple[int, int, float, str]] = []
    seeded_product_ids: list[int] = []

    for prod in PRODUCTS:
        pid = db.execute_write(
            """
            INSERT INTO products
            (name, slug, category, brand, image_url, description, advertised_original_price)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                prod["name"],
                prod["slug"],
                prod["category"],
                prod["brand"],
                prod["image_url"],
                prod["description"],
                prod["advertised_original_price"],
            ),
        )
        seeded_product_ids.append(pid)
        points = _generate_history_points(rng, prod, store_ids, days=100)
        for sid, price, rec_at in points:
            all_history_rows.append((pid, sid, price, rec_at))

    db.execute_many(
        "INSERT INTO price_history (product_id, store_id, price, recorded_at) VALUES (?, ?, ?, ?)",
        all_history_rows,
    )

    # Seed demo account so evaluator can test Watchlist & Alerts right away
    demo_user = db.query_one("SELECT id FROM users WHERE username = ?", ("demo",))
    if not demo_user:
        uid = db.execute_write(
            "INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)",
            (
                "demo",
                "demo@pricetracker.local",
                generate_password_hash("demo1234"),
            ),
        )
        # Add 2 watchlist items (MacBook Air M2 & iPhone 15)
        if len(seeded_product_ids) >= 5:
            db.execute_write(
                "INSERT INTO watchlist (user_id, product_id, saved_price) VALUES (?, ?, ?)",
                (uid, seeded_product_ids[0], 64999.0),
            )
            db.execute_write(
                "INSERT INTO watchlist (user_id, product_id, saved_price) VALUES (?, ?, ?)",
                (uid, seeded_product_ids[4], 84990.0),
            )
            # Triggered alert (iPhone 15 target 60000, currently 57999)
            db.execute_write(
                "INSERT INTO alerts (user_id, product_id, target_price) VALUES (?, ?, ?)",
                (uid, seeded_product_ids[0], 60000.0),
            )
            # Active waiting alert (Samsung S24 target 55000, currently 62999)
            db.execute_write(
                "INSERT INTO alerts (user_id, product_id, target_price) VALUES (?, ?, ?)",
                (uid, seeded_product_ids[1], 55000.0),
            )

    db.check_and_trigger_alerts()


if __name__ == "__main__":
    seed_database(force=True)
    print(f"Seeded database successfully using backend: {db.config.DB_BACKEND}")

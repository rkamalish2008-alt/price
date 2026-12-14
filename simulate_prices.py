"""
Daily price update simulator script.
Appends fresh price snapshots across stores for all products, creating realistic
daily movements (drops, steady prices, or minor increases) and evaluating price alerts.

Usage:
    python simulate_prices.py
"""

import random
from datetime import datetime

import db
from seed_data import _round_price


def simulate_daily_update() -> dict:
    """
    Record a new price snapshot for every product across all stores,
    then evaluate pending price drop alerts.
    """
    db.init_db()
    products = db.query_all("SELECT id, name, advertised_original_price FROM products")
    stores = db.query_all("SELECT id, name FROM stores")
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if not products or not stores:
        return {
            "products_updated": 0,
            "rows_inserted": 0,
            "alerts_triggered": 0,
            "timestamp": now_str,
        }
    new_rows: list[tuple[int, int, float, str]] = []

    for prod in products:
        latest_prices = db.get_latest_store_prices(prod["id"])
        store_price_map = {sp["store_id"]: float(sp["price"]) for sp in latest_prices}

        # Pick a small daily market drift (-4% to +2.5%) so the demo stays lively
        drift_pct = random.choice([-0.035, -0.02, -0.01, 0.0, 0.0, 0.01, 0.02])

        for store in stores:
            prev_price = store_price_map.get(store["id"], float(prod["advertised_original_price"]) * 0.8)
            store_jitter = random.uniform(-0.01, 0.012)
            updated = max(50.0, prev_price * (1.0 + drift_pct + store_jitter))
            updated = _round_price(updated)
            new_rows.append((prod["id"], store["id"], updated, now_str))

    db.execute_many(
        "INSERT INTO price_history (product_id, store_id, price, recorded_at) VALUES (?, ?, ?, ?)",
        new_rows,
    )

    alerts_triggered = db.check_and_trigger_alerts()
    return {
        "products_updated": len(products),
        "rows_inserted": len(new_rows),
        "alerts_triggered": alerts_triggered,
        "timestamp": now_str,
    }


if __name__ == "__main__":
    summary = simulate_daily_update()
    print(
        f"[{summary.get('timestamp')}] Simulated price updates for "
        f"{summary.get('products_updated', 0)} products "
        f"({summary.get('rows_inserted', 0)} store records). "
        f"New alerts triggered: {summary.get('alerts_triggered', 0)}."
    )

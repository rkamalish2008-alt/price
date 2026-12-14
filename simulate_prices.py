"""Daily price update simulator for Price History Tracker.

Appends a new day of simulated store prices for all products and evaluates
active user price-drop alerts, marking any reached targets as triggered.

Run manually via:
    python simulate_prices.py
"""

import random
from datetime import datetime, timedelta
from db import init_db, query_all, query_one, execute_write, execute_many


def _parse_ts(ts):
    if isinstance(ts, datetime):
        return ts
    return datetime.strptime(str(ts)[:19], "%Y-%m-%d %H:%M:%S")


def run_daily_simulation():
    """Simulate one new day of price updates across all products and stores.

    Returns:
        dict summary with `updated_rows`, `new_date`, and `triggered_alerts`.
    """
    init_db()
    products = query_all("SELECT id, name, advertised_original_price FROM products")
    stores = query_all("SELECT id, name FROM stores ORDER BY id")

    if not products or not stores:
        return {"updated_rows": 0, "new_date": None, "triggered_alerts": 0}

    latest_row = query_one("SELECT MAX(recorded_at) AS max_dt FROM price_history")
    if latest_row and latest_row["max_dt"]:
        next_dt = _parse_ts(latest_row["max_dt"]) + timedelta(days=1)
    else:
        next_dt = datetime.now().replace(hour=10, minute=0, second=0, microsecond=0)

    next_dt_str = next_dt.strftime("%Y-%m-%d %H:%M:%S")
    rng = random.Random()
    inserts = []
    latest_product_min = {}

    for prod in products:
        pid = prod["id"]
        orig_price = float(prod["advertised_original_price"])
        min_today = None

        for store in stores:
            sid = store["id"]
            prev = query_one(
                """
                SELECT price FROM price_history
                WHERE product_id = ? AND store_id = ?
                ORDER BY recorded_at DESC
                LIMIT 1
                """,
                (pid, sid),
            )
            prev_price = float(prev["price"]) if prev else orig_price

            # Realistic small daily fluctuation (-4% to +3%, occasional sharper drop)
            roll = rng.random()
            if roll < 0.15:
                pct_change = rng.uniform(-0.07, -0.025)
            elif roll < 0.85:
                pct_change = rng.uniform(-0.02, 0.02)
            else:
                pct_change = rng.uniform(0.015, 0.04)

            new_price = max(50.0, round(prev_price * (1.0 + pct_change)))
            # Keep simulated prices within a sensible range of advertised MRP
            new_price = min(new_price, round(orig_price * 1.02))
            inserts.append((pid, sid, float(new_price), next_dt_str))

            if min_today is None or new_price < min_today:
                min_today = new_price

        if min_today is not None:
            latest_product_min[pid] = min_today

    execute_many(
        "INSERT INTO price_history (product_id, store_id, price, recorded_at) VALUES (?, ?, ?, ?)",
        inserts,
    )

    # Evaluate active untriggered alerts
    active_alerts = query_all("SELECT id, product_id, target_price FROM alerts WHERE is_triggered = 0")
    triggered_count = 0
    for alert in active_alerts:
        curr_min = latest_product_min.get(alert["product_id"])
        if curr_min is not None and curr_min <= float(alert["target_price"]):
            execute_write(
                """
                UPDATE alerts
                SET is_triggered = 1, is_read = 0, triggered_at = ?
                WHERE id = ?
                """,
                (next_dt_str, alert["id"]),
            )
            triggered_count += 1

    return {
        "updated_rows": len(inserts),
        "new_date": next_dt_str[:10],
        "triggered_alerts": triggered_count,
    }


if __name__ == "__main__":
    summary = run_daily_simulation()
    print(
        f"Simulated price update for {summary['new_date']}: "
        f"{summary['updated_rows']} store prices added, "
        f"{summary['triggered_alerts']} alert(s) newly triggered."
    )

"""Genuine Discount Detector, Discount Analyzer, and Best Time to Buy advisor."""

from datetime import datetime, timedelta
from statistics import median, mean


def format_inr(amount):
    """Format a numeric amount as Indian Rupees (e.g., Rs. 14,999)."""
    value = round(float(amount))
    s = str(abs(value))
    if len(s) > 3:
        last_three = s[-3:]
        rest = s[:-3]
        parts = []
        while len(rest) > 2:
            parts.insert(0, rest[-2:])
            rest = rest[:-2]
        if rest:
            parts.insert(0, rest)
        formatted = ",".join(parts) + "," + last_three
    else:
        formatted = s
    prefix = "-Rs. " if value < 0 else "Rs. "
    return f"{prefix}{formatted}"


def _parse_dt(dt_str):
    """Parse stored SQLite/MySQL datetime string into a datetime object."""
    if isinstance(dt_str, datetime):
        return dt_str
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(str(dt_str)[:19], fmt)
        except ValueError:
            continue
    return datetime.now()


def analyze_product_pricing(product, history_rows):
    """Analyze price history and return verdict, discount stats, and buy advice.

    Args:
        product: dict containing at least `advertised_original_price`.
        history_rows: list of dicts from `price_history` joined with `stores`,
            ordered chronologically (or any order; sorted internally).

    Returns:
        dict with keys:
          current_price, best_store_name, advertised_original_price,
          advertised_discount_pct, actual_discount_pct,
          verdict, verdict_slug, verdict_explanation,
          buy_advice, buy_advice_slug, buy_advice_reason,
          stats_7d, stats_30d, stats_90d, stats_all,
          price_change_7d_pct, trend_label
    """
    advertised_orig = float(product["advertised_original_price"])

    if not history_rows:
        return {
            "current_price": advertised_orig,
            "best_store_name": "N/A",
            "advertised_original_price": advertised_orig,
            "advertised_discount_pct": 0.0,
            "actual_discount_pct": 0.0,
            "verdict": "Slightly Misleading",
            "verdict_slug": "misleading",
            "verdict_explanation": "Insufficient price history available yet.",
            "buy_advice": "Wait",
            "buy_advice_slug": "wait",
            "buy_advice_reason": "Not enough historical data to verify whether this is a low price.",
            "stats_7d": {"low": advertised_orig, "high": advertised_orig, "avg": advertised_orig},
            "stats_30d": {"low": advertised_orig, "high": advertised_orig, "avg": advertised_orig},
            "stats_90d": {"low": advertised_orig, "high": advertised_orig, "avg": advertised_orig},
            "stats_all": {"low": advertised_orig, "high": advertised_orig, "avg": advertised_orig},
            "price_change_7d_pct": 0.0,
            "trend_label": "Stable",
        }

    # Group by date (YYYY-MM-DD) to find the daily lowest available market price
    daily_best = {}
    for row in history_rows:
        dt = _parse_dt(row["recorded_at"])
        day_key = dt.strftime("%Y-%m-%d")
        price = float(row["price"])
        store_name = row.get("store_name", "Store")
        if day_key not in daily_best or price < daily_best[day_key]["price"]:
            daily_best[day_key] = {"date": dt, "price": price, "store_name": store_name}

    sorted_days = sorted(daily_best.keys())
    daily_series = [daily_best[d] for d in sorted_days]

    latest_entry = daily_series[-1]
    latest_date = latest_entry["date"]
    current_price = latest_entry["price"]
    best_store_name = latest_entry["store_name"]

    def _window_prices(days):
        if days is None:
            return [e["price"] for e in daily_series]
        cutoff = latest_date - timedelta(days=days - 1)
        vals = [e["price"] for e in daily_series if e["date"] >= cutoff]
        return vals or [current_price]

    def _calc_stats(prices):
        return {
            "low": round(min(prices), 2),
            "high": round(max(prices), 2),
            "avg": round(mean(prices), 2),
            "median": round(median(prices), 2),
        }

    prices_7d = _window_prices(7)
    prices_30d = _window_prices(30)
    prices_90d = _window_prices(90)
    prices_all = _window_prices(None)

    stats_7d = _calc_stats(prices_7d)
    stats_30d = _calc_stats(prices_30d)
    stats_90d = _calc_stats(prices_90d)
    stats_all = _calc_stats(prices_all)

    median_90 = stats_90d["median"]
    high_90 = stats_90d["high"]
    low_90 = stats_90d["low"]
    avg_90 = stats_90d["avg"]

    # Historical prices excluding the latest day (to inspect pre-sale baseline)
    baseline_90 = prices_90d[:-1] if len(prices_90d) > 5 else prices_90d
    baseline_days = len(baseline_90)

    # How many days in the last 90 days was the advertised original price actually charged?
    # Allow a 4% tolerance for minor store rounding.
    days_at_orig = sum(1 for p in baseline_90 if p >= advertised_orig * 0.96)
    orig_charge_ratio = days_at_orig / baseline_days if baseline_days > 0 else 0.0

    # How many days was the price near or below the current price (or near median)?
    days_near_median_or_lower = sum(1 for p in baseline_90 if p <= median_90 * 1.03)

    # Discount percentages
    if advertised_orig > 0:
        advertised_discount_pct = max(0.0, round((advertised_orig - current_price) / advertised_orig * 100, 1))
    else:
        advertised_discount_pct = 0.0

    if median_90 > 0:
        actual_discount_pct = round((median_90 - current_price) / median_90 * 100, 1)
    else:
        actual_discount_pct = 0.0

    # -------------------------------------------------------------------------
    # GENUINE DISCOUNT DETECTOR
    # -------------------------------------------------------------------------
    near_90_low = current_price <= low_90 * 1.06
    meaningful_drop_from_median = current_price <= median_90 * 0.90
    orig_rarely_charged = orig_charge_ratio < 0.10 and advertised_orig > median_90 * 1.08
    no_real_drop = current_price >= median_90 * 0.97

    if no_real_drop or (orig_rarely_charged and actual_discount_pct < 6.0):
        verdict = "Fake Discount"
        verdict_slug = "fake"
        if days_at_orig == 0:
            verdict_explanation = (
                f"Price was already around {format_inr(median_90)} for {days_near_median_or_lower} days "
                f"before this sale. The {format_inr(advertised_orig)} original price was never charged."
            )
        elif days_at_orig <= 8:
            verdict_explanation = (
                f"Advertised price {format_inr(advertised_orig)} was only charged for {days_at_orig} days "
                f"in the last {baseline_days} days; typical price was already {format_inr(median_90)}."
            )
        else:
            verdict_explanation = (
                f"Current price {format_inr(current_price)} is not a real drop — the 90-day median price "
                f"was {format_inr(median_90)}."
            )
    elif near_90_low and meaningful_drop_from_median and orig_charge_ratio >= 0.12:
        verdict = "Genuine Discount"
        verdict_slug = "genuine"
        verdict_explanation = (
            f"Genuine deal: {format_inr(current_price)} is near the 90-day low of {format_inr(low_90)} "
            f"and {actual_discount_pct:.1f}% below the 90-day median of {format_inr(median_90)}."
        )
    elif near_90_low and actual_discount_pct >= 12.0 and high_90 >= advertised_orig * 0.92:
        verdict = "Genuine Discount"
        verdict_slug = "genuine"
        verdict_explanation = (
            f"Real drop verified: price previously reached {format_inr(high_90)} and stayed around "
            f"{format_inr(median_90)}, now near the 90-day low of {format_inr(low_90)}."
        )
    else:
        verdict = "Slightly Misleading"
        verdict_slug = "misleading"
        if orig_rarely_charged:
            verdict_explanation = (
                f"Advertised {advertised_discount_pct:.0f}% off uses an inflated {format_inr(advertised_orig)} "
                f"tag (charged only {days_at_orig} days). Real discount vs typical {format_inr(median_90)} is {max(0.0, actual_discount_pct):.1f}%."
            )
        else:
            verdict_explanation = (
                f"Modest savings of {max(0.0, actual_discount_pct):.1f}% vs typical {format_inr(median_90)}, "
                f"though the 90-day lowest price was {format_inr(low_90)}."
            )

    # -------------------------------------------------------------------------
    # BEST TIME TO BUY ADVISOR & TREND
    # -------------------------------------------------------------------------
    price_7d_ago = prices_7d[0] if prices_7d else current_price
    price_change_7d_pct = round(((current_price - price_7d_ago) / price_7d_ago * 100), 1) if price_7d_ago else 0.0

    if current_price < stats_7d["avg"] * 0.985:
        trend_label = "Falling"
    elif current_price > stats_7d["avg"] * 1.015:
        trend_label = "Rising"
    else:
        trend_label = "Stable"

    if (current_price <= low_90 * 1.05 and current_price <= avg_90 * 0.94) or (
        verdict == "Genuine Discount" and current_price <= stats_30d["avg"] * 0.96
    ):
        buy_advice = "Buy Now"
        buy_advice_slug = "buy"
        buy_advice_reason = (
            f"Current price ({format_inr(current_price)}) is within 5% of the 90-day low ({format_inr(low_90)}) "
            f"and well below the 90-day average ({format_inr(avg_90)}). Trend is {trend_label.lower()}."
        )
    else:
        buy_advice = "Wait"
        buy_advice_slug = "wait"
        if current_price > avg_90:
            buy_advice_reason = (
                f"Current price ({format_inr(current_price)}) is above the 90-day average ({format_inr(avg_90)}). "
                f"Wait for a drop closer to the 90-day low of {format_inr(low_90)}."
            )
        else:
            buy_advice_reason = (
                f"Price ({format_inr(current_price)}) is close to its typical level (avg {format_inr(avg_90)}), "
                f"while the 90-day low was {format_inr(low_90)}. Setting a price alert is recommended."
            )

    return {
        "current_price": round(current_price, 2),
        "best_store_name": best_store_name,
        "advertised_original_price": round(advertised_orig, 2),
        "advertised_discount_pct": advertised_discount_pct,
        "actual_discount_pct": actual_discount_pct,
        "verdict": verdict,
        "verdict_slug": verdict_slug,
        "verdict_explanation": verdict_explanation,
        "buy_advice": buy_advice,
        "buy_advice_slug": buy_advice_slug,
        "buy_advice_reason": buy_advice_reason,
        "stats_7d": stats_7d,
        "stats_30d": stats_30d,
        "stats_90d": stats_90d,
        "stats_all": stats_all,
        "price_change_7d_pct": price_change_7d_pct,
        "trend_label": trend_label,
    }

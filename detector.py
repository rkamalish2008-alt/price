"""
Genuine Discount Detector, Discount Percentage Analyzer, and Best Time to Buy engine.
Evaluates a product's advertised price and current lowest store price against its
60-90 day and all-time historical price distribution.
"""

from datetime import datetime, timedelta
from statistics import mean, median
from typing import Any


def _parse_dt(val: Any) -> datetime:
    """Parse DATETIME string or datetime object into a naive datetime."""
    if isinstance(val, datetime):
        return val.replace(tzinfo=None)
    s = str(val).strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(s[:19], fmt)
        except ValueError:
            continue
    return datetime.now()


def analyze_product_pricing(
    advertised_original_price: float,
    store_prices: list[dict],
    history_rows: list[dict],
) -> dict:
    """
    Compute full pricing analytics for a product:
    - current_price (lowest across stores) & cheapest_store
    - all-time & 90-day statistics (min, max, avg, median)
    - Genuine Discount Detector verdict ("genuine", "misleading", "fake") + explanation
    - Discount Percentage Analyzer (advertised % vs actual %)
    - Best Time to Buy recommendation ("Buy Now" vs "Wait") + reasoning
    """
    adv_mrp = float(advertised_original_price)

    if store_prices:
        cheapest = min(store_prices, key=lambda r: float(r["price"]))
        current_price = float(cheapest["price"])
        cheapest_store = cheapest["store_name"]
    elif history_rows:
        current_price = float(history_rows[-1]["price"])
        cheapest_store = "Store"
    else:
        current_price = adv_mrp
        cheapest_store = "Store"

    if not history_rows:
        return {
            "current_price": current_price,
            "cheapest_store": cheapest_store,
            "advertised_original_price": adv_mrp,
            "lowest_price": current_price,
            "highest_price": adv_mrp,
            "average_price": current_price,
            "median_90d": current_price,
            "advertised_discount_pct": 0.0,
            "actual_discount_pct": 0.0,
            "real_savings": 0.0,
            "verdict": "misleading",
            "verdict_label": "Slightly Misleading",
            "verdict_color": "yellow",
            "verdict_explanation": "Not enough historical price data yet to verify this discount.",
            "buy_advice": "Wait",
            "buy_advice_color": "yellow",
            "buy_advice_reason": "Track this product for a few more days to establish a price baseline.",
        }

    # Build daily minimum price across all stores so multi-store noise doesn't skew stats
    daily_min_map: dict[str, tuple[datetime, float]] = {}
    for row in history_rows:
        dt = _parse_dt(row["recorded_at"])
        day_key = dt.strftime("%Y-%m-%d")
        price = float(row["price"])
        if day_key not in daily_min_map or price < daily_min_map[day_key][1]:
            daily_min_map[day_key] = (dt, price)

    daily_series = sorted(daily_min_map.values(), key=lambda x: x[0])
    all_prices = [p for _, p in daily_series]
    latest_dt = daily_series[-1][0]

    # 60-90 day window (up to 90 days back from latest recorded point)
    cutoff_90d = latest_dt - timedelta(days=90)
    prices_90d = [p for dt, p in daily_series if dt >= cutoff_90d]
    if not prices_90d:
        prices_90d = all_prices

    # Pre-sale baseline (days 8 to 90 ago) to catch "inflate right before sale" tricks
    cutoff_7d = latest_dt - timedelta(days=7)
    pre_sale_prices = [p for dt, p in daily_series if cutoff_90d <= dt < cutoff_7d]
    if not pre_sale_prices:
        pre_sale_prices = prices_90d

    lowest_price = round(min(all_prices), 2)
    highest_price = round(max(all_prices), 2)
    average_price = round(mean(all_prices), 2)
    avg_90d = round(mean(prices_90d), 2)
    median_90d = round(median(prices_90d), 2)
    pre_sale_median = round(median(pre_sale_prices), 2)
    max_pre_sale = max(pre_sale_prices)

    # Discount Percentage Analyzer
    if adv_mrp > 0:
        advertised_discount_pct = round(max(0.0, ((adv_mrp - current_price) / adv_mrp) * 100), 1)
    else:
        advertised_discount_pct = 0.0

    if median_90d > 0:
        actual_discount_pct = round(((median_90d - current_price) / median_90d) * 100, 1)
    else:
        actual_discount_pct = 0.0

    real_savings = round(median_90d - current_price, 2)

    # --- Genuine Discount Detector ---
    # Check how many days in the 90-day window the item actually sold near (>= 95%) the advertised original price
    days_near_adv = sum(1 for p in prices_90d if p >= adv_mrp * 0.95)
    pct_days_near_adv = days_near_adv / len(prices_90d)

    # Check if there was a sudden short pre-sale spike in the last 7 days while pre-sale prices were low
    recent_prices = [p for dt, p in daily_series if dt >= cutoff_7d]
    had_recent_spike = bool(recent_prices and max(recent_prices) >= pre_sale_median * 1.15 and max_pre_sale < adv_mrp * 0.92)

    # Genuine vs Slightly Misleading vs Fake logic
    is_near_hist_low = current_price <= lowest_price * 1.05
    meaningful_drop_vs_median = current_price <= pre_sale_median * 0.89  # >= 11% real drop

    if (
        (had_recent_spike and current_price >= pre_sale_median * 0.95)
        or (current_price >= pre_sale_median * 0.97 and advertised_discount_pct >= 15)
        or (pct_days_near_adv < 0.05 and adv_mrp > pre_sale_median * 1.25 and actual_discount_pct < 5)
    ):
        verdict = "fake"
        verdict_label = "Fake Discount"
        verdict_color = "red"
        usual_days = len(pre_sale_prices)
        if had_recent_spike:
            verdict_explanation = (
                f"Price was bumped up briefly before this sale. It already sold around "
                f"Rs. {pre_sale_median:,.0f} for most of the last {usual_days} days."
            )
        elif current_price >= pre_sale_median * 0.97:
            verdict_explanation = (
                f"Price was already Rs. {pre_sale_median:,.0f} for {usual_days} days before this sale — "
                f"the Rs. {adv_mrp:,.0f} original price was rarely charged."
            )
        else:
            verdict_explanation = (
                f"Advertised Rs. {adv_mrp:,.0f} price was charged on less than 5% of the past 90 days "
                f"(typical price: Rs. {pre_sale_median:,.0f})."
            )
    elif is_near_hist_low and meaningful_drop_vs_median and (pct_days_near_adv >= 0.12 or actual_discount_pct >= 14):
        verdict = "genuine"
        verdict_label = "Genuine Discount"
        verdict_color = "green"
        verdict_explanation = (
            f"Real price drop! Current Rs. {current_price:,.0f} is within 5% of the all-time low "
            f"(Rs. {lowest_price:,.0f}) and {abs(actual_discount_pct):.0f}% below its usual Rs. {median_90d:,.0f} price."
        )
    else:
        verdict = "misleading"
        verdict_label = "Slightly Misleading"
        verdict_color = "yellow"
        if advertised_discount_pct > actual_discount_pct + 8:
            verdict_explanation = (
                f"Advertised {advertised_discount_pct:.0f}% off compares against a high Rs. {adv_mrp:,.0f} MRP. "
                f"Real savings vs. the 90-day typical price (Rs. {median_90d:,.0f}) is {max(0.0, actual_discount_pct):.0f}%."
            )
        else:
            verdict_explanation = (
                f"Modest discount: current price is Rs. {current_price:,.0f} vs. a 90-day median of "
                f"Rs. {median_90d:,.0f} (lowest recorded: Rs. {lowest_price:,.0f})."
            )

    # --- Best Time to Buy ("Buy Now" vs "Wait") ---
    cutoff_14d = latest_dt - timedelta(days=14)
    week_curr = [p for dt, p in daily_series if dt >= cutoff_7d]
    week_prev = [p for dt, p in daily_series if cutoff_14d <= dt < cutoff_7d]
    trend_pct = 0.0
    if week_curr and week_prev and mean(week_prev) > 0:
        trend_pct = ((mean(week_curr) - mean(week_prev)) / mean(week_prev)) * 100

    pct_below_avg = ((avg_90d - current_price) / avg_90d) * 100 if avg_90d > 0 else 0.0

    if current_price <= lowest_price * 1.04:
        buy_advice = "Buy Now"
        buy_advice_color = "green"
        buy_advice_reason = (
            f"At or near its lowest recorded price (Rs. {lowest_price:,.0f}) and "
            f"{max(0.0, pct_below_avg):.0f}% below the 90-day average."
        )
    elif avg_90d > 0 and current_price <= avg_90d * 0.93 and trend_pct >= -3.0:
        buy_advice = "Buy Now"
        buy_advice_color = "green"
        buy_advice_reason = (
            f"Priced {max(0.0, pct_below_avg):.0f}% below the 90-day average "
            f"(Rs. {avg_90d:,.0f}) with stable recent pricing."
        )
    elif trend_pct <= -4.0 and current_price > lowest_price * 1.08:
        buy_advice = "Wait"
        buy_advice_color = "yellow"
        buy_advice_reason = (
            f"Prices are actively trending down ({trend_pct:.1f}% over 2 weeks) and have hit "
            f"Rs. {lowest_price:,.0f} before — consider setting a price alert."
        )
    elif current_price > avg_90d * 1.01:
        buy_advice = "Wait"
        buy_advice_color = "red"
        buy_advice_reason = (
            f"Currently above the 90-day average of Rs. {avg_90d:,.0f}. "
            f"Wait for a dip toward Rs. {lowest_price:,.0f}."
        )
    else:
        buy_advice = "Wait"
        buy_advice_color = "yellow"
        buy_advice_reason = (
            f"Hovering near its usual price (Rs. {median_90d:,.0f}). "
            f"Historically drops to Rs. {lowest_price:,.0f} during sales."
        )

    return {
        "current_price": round(current_price, 2),
        "cheapest_store": cheapest_store,
        "advertised_original_price": round(adv_mrp, 2),
        "lowest_price": lowest_price,
        "highest_price": highest_price,
        "average_price": average_price,
        "avg_90d": avg_90d,
        "median_90d": median_90d,
        "advertised_discount_pct": advertised_discount_pct,
        "actual_discount_pct": actual_discount_pct,
        "real_savings": real_savings,
        "trend_pct": round(trend_pct, 1),
        "verdict": verdict,
        "verdict_label": verdict_label,
        "verdict_color": verdict_color,
        "verdict_explanation": verdict_explanation,
        "buy_advice": buy_advice,
        "buy_advice_color": buy_advice_color,
        "buy_advice_reason": buy_advice_reason,
    }

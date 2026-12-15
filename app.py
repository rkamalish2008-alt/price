"""Price History Tracker - Main Flask Application.

Tagline: Shop Smart. Save More. Buy with Confidence.
"""

import math
import re
from collections import defaultdict
from datetime import datetime, timedelta
from functools import wraps
from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    session,
    flash,
    jsonify,
    abort,
)
from werkzeug.security import generate_password_hash, check_password_hash

from config import Config
from db import init_db, query_all, query_one, execute_write
from detector import analyze_product_pricing, format_inr
from seed_data import seed_database
from simulate_prices import run_daily_simulation

app = Flask(__name__)
app.config.from_object(Config)

# Ensure schema exists and sample data is populated on first run
init_db()
seed_database(force=False)

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
CATEGORY_LABELS = {
    "mobiles": "Mobiles",
    "laptops": "Laptops",
    "tvs": "TVs",
    "groceries": "Groceries",
    "retail": "Retail & Lifestyle",
}


# -----------------------------------------------------------------------------
# Template Filters & Context Processors
# -----------------------------------------------------------------------------
@app.template_filter("inr")
def inr_filter(value):
    """Format numeric price in Indian Rupees."""
    try:
        return format_inr(value)
    except (TypeError, ValueError):
        return "Rs. 0"


@app.template_filter("cat_label")
def category_label_filter(slug):
    """Convert category slug into a display label."""
    return CATEGORY_LABELS.get(slug, str(slug).title())


@app.context_processor
def inject_globals():
    """Expose branding, logged-in user, and unread alert count to all templates."""
    user = None
    unread_alerts = 0
    if session.get("user_id"):
        user = query_one(
            "SELECT id, name, email FROM users WHERE id = ?",
            (session["user_id"],),
        )
        if user:
            row = query_one(
                """
                SELECT COUNT(*) AS cnt
                FROM alerts
                WHERE user_id = ? AND is_triggered = 1 AND is_read = 0
                """,
                (user["id"],),
            )
            unread_alerts = row["cnt"] if row else 0
        else:
            session.pop("user_id", None)

    return {
        "app_name": Config.APP_NAME,
        "app_tagline": Config.APP_TAGLINE,
        "current_user": user,
        "unread_alerts": unread_alerts,
        "categories": CATEGORY_LABELS,
        "db_backend": Config.DB_BACKEND.upper(),
    }


def _safe_redirect_target(target, fallback):
    """Allow only relative single-slash internal redirect paths."""
    if target and target.startswith("/") and not target.startswith("//"):
        return target
    return fallback


@app.route("/favicon.ico")
def favicon():
    """Avoid noisy 404 logs when browsers request /favicon.ico."""
    return "", 204


def login_required(view_func):
    """Redirect unauthenticated visitors to the login page."""
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please log in to access your Watchlist and Price Alerts.", "warning")
            return redirect(url_for("login", next=request.path))
        return view_func(*args, **kwargs)

    return wrapped


# -----------------------------------------------------------------------------
# Data Aggregation Helpers
# -----------------------------------------------------------------------------
def _load_products_enriched():
    """Fetch all products with price history and compute pricing analysis."""
    products = query_all("SELECT * FROM products ORDER BY id ASC")
    history_rows = query_all(
        """
        SELECT ph.product_id, ph.store_id, ph.price, ph.recorded_at,
               s.name AS store_name, s.website_url
        FROM price_history ph
        JOIN stores s ON s.id = ph.store_id
        ORDER BY ph.recorded_at ASC, ph.store_id ASC
        """
    )

    history_by_product = defaultdict(list)
    for row in history_rows:
        history_by_product[row["product_id"]].append(row)

    enriched = []
    for prod in products:
        analysis = analyze_product_pricing(prod, history_by_product[prod["id"]])
        enriched.append({**prod, **analysis})
    return enriched


def _build_store_comparison(history_rows):
    """Build latest-day store price comparison table with cheapest highlighted."""
    latest_by_store = {}
    for row in history_rows:
        sid = row["store_id"]
        dt_str = str(row["recorded_at"])[:19]
        if sid not in latest_by_store or dt_str >= latest_by_store[sid]["recorded_at"]:
            latest_by_store[sid] = {
                "store_id": sid,
                "store_name": row["store_name"],
                "website_url": row["website_url"],
                "price": float(row["price"]),
                "recorded_at": dt_str,
            }

    comparisons = sorted(latest_by_store.values(), key=lambda x: x["price"])
    if comparisons:
        cheapest_price = comparisons[0]["price"]
        for item in comparisons:
            item["is_cheapest"] = item["price"] == cheapest_price
            item["diff_from_cheapest"] = round(item["price"] - cheapest_price, 2)
    return comparisons


def _build_chart_payload(history_rows, range_key="90d"):
    """Format multi-store price history and summary stats for Chart.js."""
    if not history_rows:
        return {
            "labels": [],
            "datasets": [],
            "stats": {"low": 0, "high": 0, "avg": 0, "median": 0},
        }

    # Parse timestamps and collect per-store daily prices
    parsed_dates = []
    by_store_day = defaultdict(dict)
    daily_best = {}

    for row in history_rows:
        dt_str = str(row["recorded_at"])[:10]
        dt_obj = datetime.strptime(dt_str, "%Y-%m-%d")
        parsed_dates.append(dt_obj)
        store_name = row["store_name"]
        price = float(row["price"])
        by_store_day[store_name][dt_str] = price
        if dt_str not in daily_best or price < daily_best[dt_str]:
            daily_best[dt_str] = price

    max_date = max(parsed_dates)
    days_map = {"7d": 7, "30d": 30, "90d": 90, "all": None}
    days_limit = days_map.get(range_key, 90)

    all_days = sorted(daily_best.keys())
    if days_limit is not None:
        cutoff_str = (max_date - timedelta(days=days_limit - 1)).strftime("%Y-%m-%d")
        filtered_days = [d for d in all_days if d >= cutoff_str]
    else:
        filtered_days = all_days

    best_series = [daily_best[d] for d in filtered_days]
    low_val = min(best_series) if best_series else 0
    high_val = max(best_series) if best_series else 0
    avg_val = round(sum(best_series) / len(best_series), 2) if best_series else 0

    sorted_vals = sorted(best_series)
    mid = len(sorted_vals) // 2
    if sorted_vals:
        median_val = (
            sorted_vals[mid]
            if len(sorted_vals) % 2 == 1
            else round((sorted_vals[mid - 1] + sorted_vals[mid]) / 2, 2)
        )
    else:
        median_val = 0

    store_colors = {
        "Amazon": "#F59E0B",
        "Flipkart": "#2563EB",
        "Croma": "#0D9488",
    }

    datasets = [
        {
            "label": "Lowest Market Price",
            "data": best_series,
            "borderColor": "#0F3D7A",
            "backgroundColor": "rgba(15, 61, 122, 0.12)",
            "borderWidth": 3,
            "fill": True,
            "tension": 0.25,
            "pointRadius": 2,
        }
    ]

    for store_name in sorted(by_store_day.keys()):
        color = store_colors.get(store_name, "#64748B")
        datasets.append(
            {
                "label": store_name,
                "data": [by_store_day[store_name].get(d) for d in filtered_days],
                "borderColor": color,
                "backgroundColor": "transparent",
                "borderWidth": 1.8,
                "borderDash": [4, 4],
                "fill": False,
                "tension": 0.2,
                "pointRadius": 0,
            }
        )

    return {
        "labels": filtered_days,
        "datasets": datasets,
        "stats": {
            "low": low_val,
            "high": high_val,
            "avg": avg_val,
            "median": median_val,
        },
    }


def _get_product_detail_bundle(product_id):
    """Load product, history, analysis, and store comparison for a single item."""
    product = query_one("SELECT * FROM products WHERE id = ?", (product_id,))
    if not product:
        return None

    history_rows = query_all(
        """
        SELECT ph.product_id, ph.store_id, ph.price, ph.recorded_at,
               s.name AS store_name, s.website_url
        FROM price_history ph
        JOIN stores s ON s.id = ph.store_id
        WHERE ph.product_id = ?
        ORDER BY ph.recorded_at ASC, ph.store_id ASC
        """,
        (product_id,),
    )
    analysis = analyze_product_pricing(product, history_rows)
    store_comparison = _build_store_comparison(history_rows)
    return {
        "product": {**product, **analysis},
        "history_rows": history_rows,
        "store_comparison": store_comparison,
    }


# -----------------------------------------------------------------------------
# Public Pages
# -----------------------------------------------------------------------------
@app.route("/")
def index():
    """Home page: hero search, trending price drops, and 3-step How It Works."""
    all_products = _load_products_enriched()

    # Trending price drops prioritize genuine discounts and largest actual drop %
    genuine_drops = sorted(
        [p for p in all_products if p["verdict_slug"] == "genuine"],
        key=lambda x: x["actual_discount_pct"],
        reverse=True,
    )
    # Also feature a couple of fake/misleading examples so shoppers see the detector in action
    featured_warnings = [p for p in all_products if p["verdict_slug"] == "fake"][:2]

    trending = genuine_drops[:4] + featured_warnings
    if len(trending) < 6:
        seen = {p["id"] for p in trending}
        for p in all_products:
            if p["id"] not in seen:
                trending.append(p)
            if len(trending) >= 6:
                break

    stats_summary = {
        "total_products": len(all_products),
        "genuine_count": sum(1 for p in all_products if p["verdict_slug"] == "genuine"),
        "fake_count": sum(1 for p in all_products if p["verdict_slug"] == "fake"),
    }

    return render_template(
        "index.html",
        trending_products=trending,
        stats_summary=stats_summary,
    )


@app.route("/search")
def search():
    """Product search and filtering page."""
    q = request.args.get("q", "").strip()
    category = request.args.get("category", "all").strip().lower()
    verdict = request.args.get("verdict", "all").strip().lower()
    sort_by = request.args.get("sort", "relevance").strip().lower()

    products = _load_products_enriched()

    if q:
        q_lower = q.lower()
        products = [
            p
            for p in products
            if q_lower in p["name"].lower()
            or q_lower in p["brand"].lower()
            or q_lower in p["category"].lower()
            or q_lower in p["description"].lower()
        ]

    if category and category != "all":
        products = [p for p in products if p["category"].lower() == category]

    if verdict and verdict != "all":
        products = [p for p in products if p["verdict_slug"] == verdict]

    if sort_by == "price_asc":
        products.sort(key=lambda x: x["current_price"])
    elif sort_by == "price_desc":
        products.sort(key=lambda x: x["current_price"], reverse=True)
    elif sort_by == "discount_desc":
        products.sort(key=lambda x: x["actual_discount_pct"], reverse=True)
    else:
        # Relevance: genuine deals first, then actual discount
        order_rank = {"genuine": 0, "misleading": 1, "fake": 2}
        products.sort(key=lambda x: (order_rank.get(x["verdict_slug"], 3), -x["actual_discount_pct"]))

    return render_template(
        "search.html",
        products=products,
        q=q,
        selected_category=category,
        selected_verdict=verdict,
        selected_sort=sort_by,
    )


@app.route("/product/<int:product_id>")
def product_detail(product_id):
    """Product detail page with Chart.js history, verdict, comparison, and alerts."""
    bundle = _get_product_detail_bundle(product_id)
    if not bundle:
        abort(404)

    initial_chart = _build_chart_payload(bundle["history_rows"], range_key="90d")

    in_watchlist = False
    user_alerts = []
    if session.get("user_id"):
        wl = query_one(
            "SELECT id FROM watchlist WHERE user_id = ? AND product_id = ?",
            (session["user_id"], product_id),
        )
        in_watchlist = wl is not None
        user_alerts = query_all(
            """
            SELECT * FROM alerts
            WHERE user_id = ? AND product_id = ?
            ORDER BY created_at DESC
            """,
            (session["user_id"], product_id),
        )

    return render_template(
        "product.html",
        product=bundle["product"],
        store_comparison=bundle["store_comparison"],
        initial_chart=initial_chart,
        in_watchlist=in_watchlist,
        user_alerts=user_alerts,
    )


@app.route("/api/product/<int:product_id>/history")
def api_product_history(product_id):
    """JSON endpoint serving Chart.js price history for 7d, 30d, 90d, or all."""
    range_key = request.args.get("range", "90d").lower()
    if range_key not in ("7d", "30d", "90d", "all"):
        range_key = "90d"

    product = query_one("SELECT id FROM products WHERE id = ?", (product_id,))
    if not product:
        return jsonify({"error": "Product not found"}), 404

    history_rows = query_all(
        """
        SELECT ph.product_id, ph.store_id, ph.price, ph.recorded_at,
               s.name AS store_name
        FROM price_history ph
        JOIN stores s ON s.id = ph.store_id
        WHERE ph.product_id = ?
        ORDER BY ph.recorded_at ASC, ph.store_id ASC
        """,
        (product_id,),
    )
    payload = _build_chart_payload(history_rows, range_key=range_key)
    return jsonify(payload)


@app.route("/about")
def about():
    """About page explaining the problem, target users, and detection algorithm."""
    return render_template("about.html")


# -----------------------------------------------------------------------------
# User Watchlist & Price Drop Alerts
# -----------------------------------------------------------------------------
@app.route("/dashboard")
@login_required
def dashboard():
    """Logged-in user dashboard for Watchlist items and Price Drop Alerts."""
    user_id = session["user_id"]
    all_products = {p["id"]: p for p in _load_products_enriched()}

    raw_watchlist = query_all(
        """
        SELECT id, product_id, added_price, created_at
        FROM watchlist
        WHERE user_id = ?
        ORDER BY created_at DESC
        """,
        (user_id,),
    )
    watchlist_items = []
    for item in raw_watchlist:
        prod = all_products.get(item["product_id"])
        if not prod:
            continue
        added_p = float(item["added_price"])
        curr_p = float(prod["current_price"])
        delta = round(curr_p - added_p, 2)
        delta_pct = round((delta / added_p) * 100, 1) if added_p else 0.0
        watchlist_items.append(
            {
                "watchlist_id": item["id"],
                "added_price": added_p,
                "created_at": str(item["created_at"])[:10],
                "delta": delta,
                "delta_pct": delta_pct,
                "product": prod,
            }
        )

    raw_alerts = query_all(
        """
        SELECT *
        FROM alerts
        WHERE user_id = ?
        ORDER BY is_triggered DESC, created_at DESC
        """,
        (user_id,),
    )
    alerts_list = []
    triggered_notifications = []
    for al in raw_alerts:
        prod = all_products.get(al["product_id"])
        if not prod:
            continue
        entry = {**al, "product": prod}
        alerts_list.append(entry)
        if al["is_triggered"]:
            triggered_notifications.append(entry)

    return render_template(
        "dashboard.html",
        watchlist_items=watchlist_items,
        alerts_list=alerts_list,
        triggered_notifications=triggered_notifications,
    )


@app.route("/watchlist/toggle/<int:product_id>", methods=["POST"])
@login_required
def toggle_watchlist(product_id):
    """Add or remove a product from the logged-in user's watchlist."""
    user_id = session["user_id"]
    bundle = _get_product_detail_bundle(product_id)
    if not bundle:
        abort(404)

    existing = query_one(
        "SELECT id FROM watchlist WHERE user_id = ? AND product_id = ?",
        (user_id, product_id),
    )

    if existing:
        execute_write("DELETE FROM watchlist WHERE id = ?", (existing["id"],))
        flash(f"Removed '{bundle['product']['name']}' from your watchlist.", "info")
        saved = False
    else:
        curr_price = bundle["product"]["current_price"]
        execute_write(
            "INSERT INTO watchlist (user_id, product_id, added_price) VALUES (?, ?, ?)",
            (user_id, product_id, curr_price),
        )
        flash(f"Saved '{bundle['product']['name']}' to your watchlist at {format_inr(curr_price)}.", "success")
        saved = True

    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return jsonify({"saved": saved})

    next_url = _safe_redirect_target(
        request.form.get("next"),
        url_for("product_detail", product_id=product_id),
    )
    return redirect(next_url)


@app.route("/alerts/create/<int:product_id>", methods=["POST"])
@login_required
def create_alert(product_id):
    """Create a price drop alert for a product."""
    user_id = session["user_id"]
    bundle = _get_product_detail_bundle(product_id)
    if not bundle:
        abort(404)

    raw_target = request.form.get("target_price", "").strip()
    try:
        target_price = float(raw_target)
    except ValueError:
        flash("Please enter a valid numeric target price.", "error")
        return redirect(url_for("product_detail", product_id=product_id))

    if not math.isfinite(target_price) or target_price <= 0 or target_price > 10000000:
        flash("Target price must be between Rs. 1 and Rs. 1,00,00,000.", "error")
        return redirect(url_for("product_detail", product_id=product_id))

    curr_price = float(bundle["product"]["current_price"])
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    is_triggered = 1 if curr_price <= target_price else 0
    triggered_at = now_str if is_triggered else None

    execute_write(
        """
        INSERT INTO alerts (user_id, product_id, target_price, is_triggered, is_read, triggered_at)
        VALUES (?, ?, ?, ?, 0, ?)
        """,
        (user_id, product_id, round(target_price, 2), is_triggered, triggered_at),
    )

    if is_triggered:
        flash(
            f"Price alert triggered immediately! Current price ({format_inr(curr_price)}) "
            f"is already at or below your target of {format_inr(target_price)}.",
            "success",
        )
    else:
        flash(
            f"Price alert set for {format_inr(target_price)}. You'll get an in-app notification when it drops.",
            "success",
        )

    return redirect(url_for("product_detail", product_id=product_id))


@app.route("/alerts/delete/<int:alert_id>", methods=["POST"])
@login_required
def delete_alert(alert_id):
    """Delete an alert belonging to the logged-in user."""
    user_id = session["user_id"]
    alert = query_one("SELECT id FROM alerts WHERE id = ? AND user_id = ?", (alert_id, user_id))
    if not alert:
        flash("Alert not found.", "error")
    else:
        execute_write("DELETE FROM alerts WHERE id = ?", (alert_id,))
        flash("Price alert removed.", "info")

    next_url = _safe_redirect_target(request.form.get("next"), url_for("dashboard"))
    return redirect(next_url)


@app.route("/alerts/mark-read", methods=["POST"])
@login_required
def mark_alerts_read():
    """Mark all triggered alerts for the current user as read."""
    execute_write(
        "UPDATE alerts SET is_read = 1 WHERE user_id = ? AND is_triggered = 1",
        (session["user_id"],),
    )
    flash("All notifications marked as read.", "info")
    return redirect(url_for("dashboard"))


@app.route("/simulate-day", methods=["POST"])
@login_required
def simulate_day():
    """Trigger one simulated daily price update to demonstrate live alert triggers."""
    summary = run_daily_simulation()
    flash(
        f"Simulated daily prices for {summary['new_date']}: updated {summary['updated_rows']} "
        f"store entries, {summary['triggered_alerts']} new alert(s) triggered.",
        "success" if summary["triggered_alerts"] > 0 else "info",
    )
    return redirect(url_for("dashboard"))


# -----------------------------------------------------------------------------
# Authentication Routes
# -----------------------------------------------------------------------------
@app.route("/register", methods=["GET", "POST"])
def register():
    """Register a new shopper account with hashed password."""
    if session.get("user_id"):
        return redirect(url_for("dashboard"))

    form_data = {"name": "", "email": ""}
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        form_data = {"name": name, "email": email}

        if len(name) < 2 or len(name) > 100:
            flash("Please enter your full name (at least 2 characters).", "error")
            return render_template("register.html", form_data=form_data), 400

        if not EMAIL_REGEX.match(email):
            flash("Please enter a valid email address.", "error")
            return render_template("register.html", form_data=form_data), 400

        if len(password) < 6:
            flash("Password must be at least 6 characters long.", "error")
            return render_template("register.html", form_data=form_data), 400

        if password != confirm:
            flash("Passwords do not match.", "error")
            return render_template("register.html", form_data=form_data), 400

        existing = query_one("SELECT id FROM users WHERE email = ?", (email,))
        if existing:
            flash("An account with that email already exists. Please log in.", "warning")
            return render_template("register.html", form_data=form_data), 409

        uid = execute_write(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            (name, email, generate_password_hash(password)),
        )
        session["user_id"] = uid
        flash(f"Welcome to Price History Tracker, {name}!", "success")
        return redirect(url_for("dashboard"))

    return render_template("register.html", form_data=form_data)


@app.route("/login", methods=["GET", "POST"])
def login():
    """Authenticate an existing user and create a session."""
    if session.get("user_id"):
        return redirect(url_for("dashboard"))

    email = ""
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not EMAIL_REGEX.match(email) or not password:
            flash("Please enter both a valid email and password.", "error")
            return render_template("login.html", email=email), 400

        user = query_one("SELECT * FROM users WHERE email = ?", (email,))
        if not user or not check_password_hash(user["password_hash"], password):
            flash("Invalid email or password.", "error")
            return render_template("login.html", email=email), 401

        session["user_id"] = user["id"]
        flash(f"Welcome back, {user['name']}!", "success")
        next_url = _safe_redirect_target(
            request.args.get("next") or request.form.get("next"),
            url_for("dashboard"),
        )
        return redirect(next_url)

    return render_template("login.html", email=email)


@app.route("/logout", methods=["POST"])
def logout():
    """Clear user session and redirect to home page."""
    session.pop("user_id", None)
    flash("You have been logged out.", "info")
    return redirect(url_for("index"))


# -----------------------------------------------------------------------------
# Error Handlers
# -----------------------------------------------------------------------------
@app.errorhandler(404)
def not_found(error):
    """Render friendly 404 page."""
    return render_template("404.html"), 404


@app.errorhandler(500)
def server_error(error):
    """Render friendly 500 page."""
    return render_template("500.html"), 500


if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)
